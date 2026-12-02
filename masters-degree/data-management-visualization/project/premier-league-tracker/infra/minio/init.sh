#!/bin/sh
set -eu

export MC_CONFIG_DIR=/tmp/.mc
BUCKET="${MINIO_BUCKET:-epl-warehouse}"
ENDPOINT="${MINIO_ENDPOINT:-http://minio:9000}"

echo "[minio-init] Waiting for MinIO at ${ENDPOINT}..."
until mc alias set local "${ENDPOINT}" "${MINIO_ROOT_USER}" "${MINIO_ROOT_PASSWORD}" >/dev/null 2>&1; do
  sleep 2
done

mc mb --ignore-existing "local/${BUCKET}"

# Policy 1: Ingest — write bronze, quarantine, ops, logs; explicitly deny DeleteObject on bronze/*
cat > /tmp/pol-ingest.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
      "Resource": ["arn:aws:s3:::${BUCKET}"]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": [
        "arn:aws:s3:::${BUCKET}/warehouse/bronze/*",
        "arn:aws:s3:::${BUCKET}/warehouse/ops/*",
        "arn:aws:s3:::${BUCKET}/quarantine/*",
        "arn:aws:s3:::${BUCKET}/logs/*"
      ]
    },
    {
      "Effect": "Deny",
      "Action": ["s3:DeleteObject"],
      "Resource": ["arn:aws:s3:::${BUCKET}/warehouse/bronze/*"]
    }
  ]
}
EOF

# Policy 2: Transform (dbt/Dagster) — read bronze; full rw on silver/gold_staging/gold/ops/logs; bronze immutable
cat > /tmp/pol-transform.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
      "Resource": ["arn:aws:s3:::${BUCKET}"]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::${BUCKET}/warehouse/bronze/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": [
        "arn:aws:s3:::${BUCKET}/warehouse/silver/*",
        "arn:aws:s3:::${BUCKET}/warehouse/gold_staging/*",
        "arn:aws:s3:::${BUCKET}/warehouse/gold/*",
        "arn:aws:s3:::${BUCKET}/warehouse/ops/*",
        "arn:aws:s3:::${BUCKET}/logs/*"
      ]
    },
    {
      "Effect": "Deny",
      "Action": ["s3:DeleteObject"],
      "Resource": ["arn:aws:s3:::${BUCKET}/warehouse/bronze/*"]
    }
  ]
}
EOF

# Policy 3: BI (Superset) — read-only on gold/* and ops/* only
cat > /tmp/pol-bi-ro.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
      "Resource": ["arn:aws:s3:::${BUCKET}"]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": [
        "arn:aws:s3:::${BUCKET}/warehouse/gold/*",
        "arn:aws:s3:::${BUCKET}/warehouse/ops/*"
      ]
    }
  ]
}
EOF

mc admin policy create local pol-ingest /tmp/pol-ingest.json
mc admin policy create local pol-transform /tmp/pol-transform.json
mc admin policy create local pol-bi-ro /tmp/pol-bi-ro.json

ensure_user() {
  user="$1"
  secret="$2"
  policy="$3"
  mc admin user add local "${user}" "${secret}" >/dev/null 2>&1 || true
  mc admin policy attach local "${policy}" --user "${user}" >/dev/null 2>&1 || true
}

ensure_user "${MINIO_INGEST_KEY}" "${MINIO_INGEST_SECRET}" pol-ingest
ensure_user "${MINIO_TRANSFORM_KEY}" "${MINIO_TRANSFORM_SECRET}" pol-transform
ensure_user "${MINIO_BI_KEY}" "${MINIO_BI_SECRET}" pol-bi-ro

echo "[minio-init] Bucket '${BUCKET}' and 3 least-privilege policies ready."
