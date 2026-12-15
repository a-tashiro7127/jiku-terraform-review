"""変更、削除、置き換えの plan を作るための、架空の state を生成する。

実在の環境の state ではない。ID、ARN、名前はすべて架空である。
apply を実行せずに変更の plan を得るために使う。

使い方: python3 make_state.py <terraform providers schema -json の出力> > terraform.tfstate
"""

import json
import sys

PROVIDER = "registry.terraform.io/hashicorp/aws"


def policy(statement):
    return json.dumps({"Version": "2012-10-17", "Statement": [statement]})


RESOURCES = [
    ("aws_db_instance", "replaced", {"id": "db-EXAMPLE1", "identifier": "example-replaced", "engine": "postgres", "instance_class": "db.t4g.micro", "allocated_storage": 20, "username": "olduser", "password": "EXAMPLE-ONLY-not-a-real-password", "skip_final_snapshot": False, "final_snapshot_identifier": "example-final", "deletion_protection": False}),
    ("aws_db_instance", "unprotect", {"id": "db-EXAMPLE2", "identifier": "example-unprotect", "engine": "postgres", "instance_class": "db.t4g.micro", "allocated_storage": 20, "username": "example", "password": "EXAMPLE-ONLY-not-a-real-password", "deletion_protection": True, "skip_final_snapshot": False}),
    ("aws_dynamodb_table", "removed", {"id": "example-removed", "name": "example-removed", "billing_mode": "PAY_PER_REQUEST", "hash_key": "id", "attribute": [{"name": "id", "type": "S"}]}),
    ("aws_iam_policy", "widen", {"id": "arn:aws:iam::000000000000:policy/example-widen", "arn": "arn:aws:iam::000000000000:policy/example-widen", "name": "example-widen", "path": "/", "policy": policy({"Effect": "Allow", "Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::example-bucket/*"})}),
    ("aws_iam_role", "trust", {"id": "example-trust", "name": "example-trust", "path": "/", "assume_role_policy": policy({"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"Service": "ec2.amazonaws.com"}})}),
    ("aws_iam_role_policy_attachment", "swap", {"id": "example-trust-0001", "role": "example-trust", "policy_arn": "arn:aws:iam::aws:policy/ReadOnlyAccess"}),
    ("aws_s3_bucket_public_access_block", "open", {"id": "example-open-bucket", "bucket": "example-open-bucket", "block_public_acls": True, "block_public_policy": True, "ignore_public_acls": True, "restrict_public_buckets": True}),
    ("aws_s3_bucket_public_access_block", "removed", {"id": "example-removed-bucket", "bucket": "example-removed-bucket", "block_public_acls": True, "block_public_policy": True, "ignore_public_acls": True, "restrict_public_buckets": True}),
    ("aws_s3_bucket", "force", {"id": "example-force-bucket", "bucket": "example-force-bucket", "force_destroy": False}),
    ("aws_security_group_rule", "widen", {"id": "sgrule-0000000001", "type": "ingress", "security_group_id": "sg-00000000000000001", "protocol": "tcp", "from_port": 5432, "to_port": 5432, "cidr_blocks": ["10.0.0.0/8"]}),
    ("aws_security_group", "inline", {"id": "sg-00000000000000002", "name": "example-inline", "vpc_id": "vpc-00000000000000001", "description": "Managed by Terraform", "ingress": [{"cidr_blocks": ["10.0.0.0/8"], "description": "", "from_port": 22, "ipv6_cidr_blocks": [], "prefix_list_ids": [], "protocol": "tcp", "security_groups": [], "self": False, "to_port": 22}], "egress": []}),
    ("aws_lb", "unprotect", {"id": "arn:aws:elasticloadbalancing:ap-northeast-1:000000000000:loadbalancer/app/example-lb/0000000000000001", "arn": "arn:aws:elasticloadbalancing:ap-northeast-1:000000000000:loadbalancer/app/example-lb/0000000000000001", "name": "example-lb", "internal": True, "load_balancer_type": "application", "subnets": ["subnet-00000000000000001", "subnet-00000000000000002"], "enable_deletion_protection": True}),
    ("aws_ebs_volume", "cbd", {"id": "vol-00000000000000001", "availability_zone": "ap-northeast-1a", "size": 10}),
    ("aws_sqs_queue", "original", {"id": "https://sqs.ap-northeast-1.amazonaws.com/000000000000/example-queue", "name": "example-queue"}),
]


def main():
    with open(sys.argv[1], encoding="utf-8") as handle:
        schemas = json.load(handle)["provider_schemas"][PROVIDER]["resource_schemas"]
    state = {
        "version": 4,
        "terraform_version": "1.15.7",
        "serial": 1,
        "lineage": "00000000-0000-0000-0000-000000000000",
        "outputs": {},
        "resources": [
            {
                "mode": "managed",
                "type": resource_type,
                "name": name,
                "provider": f'provider["{PROVIDER}"]',
                "instances": [{"schema_version": schemas[resource_type]["version"], "attributes": attributes, "sensitive_attributes": []}],
            }
            for resource_type, name, attributes in RESOURCES
        ],
    }
    json.dump(state, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
