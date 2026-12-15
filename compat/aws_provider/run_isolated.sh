#!/bin/sh
# 隔離した環境で terraform を実行する。
# - 環境変数を引き継がない(認証情報、AWS のプロファイル、Terraform の設定を使わない)。
# - HOME と Terraform の設定ファイルを、空の作業用ディレクトリに向ける。
# - 通信を、使えないプロキシに向ける。AWS API へは到達できない。
# - AWS_ACCESS_KEY_ID と AWS_SECRET_ACCESS_KEY は、プロバイダーの初期化を通すための
#   意味のない文字列で、認証情報ではない。
# 最初の terraform init だけは、プロバイダーを取得するために ALLOW_NETWORK=1 を付けて実行する。
set -eu
WORK_HOME="${COMPAT_HOME:?COMPAT_HOME に空の作業用ディレクトリを指定する}"
: > "$WORK_HOME/empty.tfrc"
if [ "${ALLOW_NETWORK:-0}" = "1" ]; then
  exec env -i PATH="$PATH" HOME="$WORK_HOME" TF_CLI_CONFIG_FILE="$WORK_HOME/empty.tfrc" \
    TF_IN_AUTOMATION=1 CHECKPOINT_DISABLE=1 terraform "$@"
fi
exec env -i PATH="$PATH" HOME="$WORK_HOME" TF_CLI_CONFIG_FILE="$WORK_HOME/empty.tfrc" \
  TF_IN_AUTOMATION=1 CHECKPOINT_DISABLE=1 \
  AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null AWS_EC2_METADATA_DISABLED=true \
  AWS_ACCESS_KEY_ID=not-a-real-key AWS_SECRET_ACCESS_KEY=not-a-real-secret \
  HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 terraform "$@"
