# mock provider を使った plan だけのテスト。認証情報を使わず、apply もしない。
mock_provider "aws" {}

run "plan_only" {
  command = plan

  assert {
    condition     = aws_security_group_rule.ssh_v4.cidr_blocks[0] == "0.0.0.0/0"
    error_message = "cidr_blocks の属性名または値が想定と違う"
  }
  assert {
    condition     = aws_vpc_security_group_ingress_rule.https_v6.cidr_ipv6 == "::/0"
    error_message = "cidr_ipv6 の属性名または値が想定と違う"
  }
  assert {
    condition     = aws_s3_bucket_public_access_block.partial.block_public_policy == false
    error_message = "block_public_policy の属性名または値が想定と違う"
  }
  assert {
    condition     = aws_iam_role_policy_attachment.admin.policy_arn == "arn:aws:iam::aws:policy/AdministratorAccess"
    error_message = "policy_arn の属性名または値が想定と違う"
  }
  assert {
    condition     = aws_db_instance.new.deletion_protection == null || aws_db_instance.new.deletion_protection == false
    error_message = "deletion_protection の属性名が想定と違う"
  }
}
