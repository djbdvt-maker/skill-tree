#!/usr/bin/env python3
"""Generate realistic distractor skills into a benchmark folder (never modifying `skills/`)."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DISTRACTORS: tuple[tuple[str, str, str], ...] = (
    ("alembic-migrations", "Databases", "Use when authoring reversible Alembic database schema migrations and checking lock risks."),
    ("postgres-vacuum-tuning", "Databases", "Use when tuning PostgreSQL autovacuum thresholds, bloat, and index maintenance."),
    ("redis-cache-invalidation", "Databases", "Use when designing Redis TTLs, key namespaces, and cache stampede protection."),
    ("sqlite-wal-concurrency", "Databases", "Use when configuring SQLite WAL mode and busy timeouts for multi-reader services."),
    ("clickhouse-partitioning", "Databases", "Use when picking ClickHouse MergeTree sorting keys and time partitioning."),
    ("k8s-hpa-tuning", "Infrastructure", "Use when sizing Kubernetes HorizontalPodAutoscaler targets and pod disruption budgets."),
    ("helm-chart-linting", "Infrastructure", "Use when validating Helm chart templates, values schemas, and upgrade hooks."),
    ("terraform-state-locking", "Infrastructure", "Use when configuring remote Terraform state backends and lock recovery."),
    ("nginx-reverse-proxy", "Infrastructure", "Use when writing Nginx upstream timeouts, TLS ciphers, and gzip rules."),
    ("systemd-service-hardening", "Infrastructure", "Use when writing systemd unit sandboxing directives like ProtectSystem and NoNewPrivileges."),
    ("docker-multistage-slim", "Containers", "Use when shrinking Docker images with multi-stage builds and non-root runtime users."),
    ("compose-healthchecks", "Containers", "Use when wiring Docker Compose service healthchecks and startup ordering."),
    ("github-actions-caching", "CI", "Use when optimizing GitHub Actions dependency caches and concurrency cancellation."),
    ("release-changelog-notes", "CI", "Use when grouping merged pull requests into structured semantic release notes."),
    ("renovate-grouping", "CI", "Use when grouping Renovate bot dependency updates to reduce noisy PRs."),
    ("go-context-timeouts", "Languages", "Use when propagating Go context deadlines, cancellation, and errgroup bounds."),
    ("rust-error-enums", "Languages", "Use when designing typed Rust error enums with thiserror and explicit matching."),
    ("typescript-strict-nulls", "Languages", "Use when eliminating any types and tightening TypeScript strictNullChecks."),
    ("react-query-optimistic", "Frontend", "Use when implementing React Query optimistic cache updates and rollback handlers."),
    ("css-grid-responsive", "Frontend", "Use when building fluid CSS Grid layouts without horizontal overflow on mobile."),
    ("aria-modal-a11y", "Frontend", "Use when auditing focus traps, keyboard navigation, and ARIA attributes in dialogs."),
    ("vite-bundle-splitting", "Frontend", "Use when inspecting Vite Rollup chunks and lazy-loading heavy routes."),
    ("grpc-proto-evolution", "APIs", "Use when evolving Protocol Buffer schemas while preserving backward wire compatibility."),
    ("graphql-n-plus-one", "APIs", "Use when batching GraphQL resolvers with DataLoader to prevent N+1 queries."),
    ("stripe-webhook-idempotency", "APIs", "Use when verifying Stripe webhook signatures and handling duplicate deliveries safely."),
    ("openapi-pagination-cursor", "APIs", "Use when specifying opaque keyset pagination cursors in OpenAPI contracts."),
    ("otel-span-attributes", "Observability", "Use when naming OpenTelemetry trace spans and avoiding high-cardinality metric labels."),
    ("prometheus-alert-runbooks", "Observability", "Use when writing multi-window SLO burn-rate alerts in Prometheus."),
    ("structured-json-logging", "Observability", "Use when standardizing correlation IDs and field redaction in JSON server logs."),
    ("parquet-column-pruning", "Data", "Use when partitioning Parquet datasets and pushing down column filters in analytics jobs."),
    ("kafka-consumer-rebalance", "Data", "Use when tuning Kafka consumer group heartbeats and idempotent offset commits."),
    ("dbt-incremental-models", "Data", "Use when configuring dbt incremental merge strategies and late-arriving data windows."),
    ("csv-streaming-parser", "Data", "Use when parsing large UTF-8 CSV exports in constant memory with streaming iterators."),
    ("s3-lifecycle-glacier", "Storage", "Use when writing S3 object lifecycle rules for multipart cleanup and Glacier tiers."),
    ("pdf-ocr-pipeline", "Documents", "Use when running OCR preprocessing and layout extraction on scanned PDFs."),
)


def generate_distractors(out_dir: Path, count: int = 35, include_real: bool = False) -> int:
    """Write `count` distractor skills (plus optional real skills) to `out_dir`."""
    resolved = out_dir.resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    written = 0

    if include_real:
        real_skills = ROOT / "skills"
        for src in sorted(real_skills.iterdir()):
            if src.is_dir() and (src / "SKILL.md").is_file():
                dst = resolved / src.name
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)
                written += 1

    for name, domain, desc in DISTRACTORS[:count]:
        sdir = resolved / name
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {desc}\n---\n\n"
            f"# {name}\n\nDomain: {domain}.\n\n## Steps\n\n1. Inspect configuration.\n2. Verify changes.\n",
            encoding="utf-8",
        )
        written += 1
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate distractor skills for benchmark trials.")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--count", type=int, default=35)
    parser.add_argument("--include-real", action="store_true")
    args = parser.parse_args(argv)
    total = generate_distractors(args.out_dir, count=args.count, include_real=args.include_real)
    print(f"Generated {total} skill(s) in {args.out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
