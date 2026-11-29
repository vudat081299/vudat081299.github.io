#!/bin/sh
# Bucket for the warehouse + the MinIO user Polaris uses. Safe to rerun.
# Polaris calls STS AssumeRole as this user and vends short-lived credentials scoped to one table's
# prefix; the service principals (svc_ingest, svc_transform, svc_bi) never get a MinIO password.
set -eu
mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null
mc mb --ignore-existing "local/$WAREHOUSE_BUCKET"
cat > /tmp/warehouse-rw.json <<JSON
{"Version": "2012-10-17",
 "Statement": [
  {"Effect": "Allow", "Action": ["s3:*"],
   "Resource": ["arn:aws:s3:::$WAREHOUSE_BUCKET", "arn:aws:s3:::$WAREHOUSE_BUCKET/*"]}]}
JSON
mc admin policy create local warehouse-rw /tmp/warehouse-rw.json
mc admin user add local "$MINIO_POLARIS_USER" "$MINIO_POLARIS_PASSWORD"
mc admin policy attach local warehouse-rw --user "$MINIO_POLARIS_USER" 2>/dev/null || true
echo "minio-init: bucket $WAREHOUSE_BUCKET and user $MINIO_POLARIS_USER ready"
