"""anp-landing: descobre, baixa, prepara e envia os CSVs da ANP para o Volume de landing.

Exemplos:
    anp-landing --since 2023-01 --dry-run
    anp-landing --since 2023-01 --volume /Volumes/anp_dev/bronze/landing --profile DEFAULT
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from lakehouse_anp.config import load_source

from .catalog import DATASETS, PAGE_URL, filter_catalog, missing_periods, parse_catalog
from .download import download, http_get
from .normalize import landing_name, prepare

log = logging.getLogger("anp_landing")

DEFAULT_CONFIG = Path("conf/sources/precos_revenda.yml")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="anp-landing", description=__doc__.splitlines()[0])
    p.add_argument("--since", required=True, help="primeiro período, AAAA-MM")
    p.add_argument("--until", help="último período, AAAA-MM (padrão: o mais recente publicado)")
    p.add_argument("--datasets", default=",".join(DATASETS), help="lista separada por vírgula")
    p.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="contrato da fonte")
    p.add_argument("--cache-dir", type=Path, default=Path("data/landing"), help="cache local dos CSVs")
    p.add_argument("--volume", help="raiz do Volume, ex.: /Volumes/anp_dev/bronze/landing")
    p.add_argument("--profile", help="perfil do ~/.databrickscfg (padrão: variáveis de ambiente)")
    p.add_argument("--force", action="store_true", help="baixa de novo mesmo se estiver no cache")
    p.add_argument("--dry-run", action="store_true", help="só lista o que seria feito")
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args(argv)
    source = load_source(args.config)
    datasets = {d.strip() for d in args.datasets.split(",") if d.strip()}
    if unknown := datasets - set(DATASETS):
        raise SystemExit(f"datasets desconhecidos: {sorted(unknown)}")

    catalog = parse_catalog(http_get(PAGE_URL).decode("utf-8", "replace"))
    files = filter_catalog(catalog, datasets, args.since, args.until)
    for d in sorted(datasets):
        if gaps := missing_periods(files, d):
            log.warning("%s: meses sem arquivo publicado: %s", d, ", ".join(gaps))
    log.info("%d arquivos no intervalo", len(files))

    if args.dry_run:
        for sf in files:
            print(f"{sf.dataset:16} {sf.period}  {sf.url}")
        return 0

    if not args.volume:
        raise SystemExit("--volume é obrigatório fora do --dry-run")
    if not args.volume.startswith("/Volumes/"):
        # No Git Bash, /Volumes/... vira C:/Program Files/Git/Volumes/... (use MSYS_NO_PATHCONV=1).
        raise SystemExit(f"--volume precisa começar com /Volumes/, recebido: {args.volume}")

    from databricks.sdk import WorkspaceClient

    from .upload import VolumeWriter

    writer = VolumeWriter(WorkspaceClient(profile=args.profile), args.volume)
    sent = skipped = 0
    for sf in files:
        csv_path, _ = download(sf, args.cache_dir, force=args.force)
        prepared = prepare(csv_path.read_bytes(), source.expected_source_columns)
        if prepared.extra_columns:
            log.warning("%s %s: colunas novas na origem: %s", sf.dataset, sf.period, prepared.extra_columns)

        relative = f"{source.landing.path}/{landing_name(sf, prepared.sha256)}"
        directory, _, name = relative.rpartition("/")
        existing = writer.existing(directory)
        if name in existing:
            skipped += 1
            continue
        if any(n.startswith(f"{sf.period}__") for n in existing):
            log.warning("%s %s: conteúdo mudou desde o último envio (revisão da ANP)", sf.dataset, sf.period)
        writer.write(relative, prepared.data)
        sent += 1
        log.info("enviado %s (%s, %.1f MB)", relative, prepared.encoding, len(prepared.data) / 1e6)

    log.info("concluído: %d enviados, %d já estavam no Volume", sent, skipped)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
