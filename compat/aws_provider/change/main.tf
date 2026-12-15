# 変更、削除、置き換えの plan。手書きの架空の state を基にし、refresh はしない。
resource "aws_db_instance" "replaced" {
  identifier          = "example-replaced"
  engine              = "postgres"
  instance_class      = "db.t4g.micro"
  allocated_storage   = 20
  username            = "newuser"
  password            = "EXAMPLE-ONLY-not-a-real-password"
  skip_final_snapshot = false
  final_snapshot_identifier = "example-final"
}

resource "aws_db_instance" "unprotect" {
  identifier          = "example-unprotect"
  engine              = "postgres"
  instance_class      = "db.t4g.micro"
  allocated_storage   = 20
  username            = "example"
  password            = "EXAMPLE-ONLY-not-a-real-password"
  deletion_protection = false
  skip_final_snapshot = true
}

resource "aws_iam_policy" "widen" {
  name = "example-widen"
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "*", Resource = "*" }]
  })
}

resource "aws_iam_role" "trust" {
  name = "example-trust"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "lambda.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "swap" {
  role       = "example-trust"
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

resource "aws_s3_bucket_public_access_block" "open" {
  bucket                  = "example-open-bucket"
  block_public_acls       = true
  block_public_policy     = false
  ignore_public_acls      = true
  restrict_public_buckets = false
}

resource "aws_s3_bucket" "force" {
  bucket        = "example-force-bucket"
  force_destroy = true
}

resource "aws_security_group_rule" "widen" {
  type              = "ingress"
  security_group_id = "sg-00000000000000001"
  protocol          = "tcp"
  from_port         = 5432
  to_port           = 5432
  cidr_blocks       = ["0.0.0.0/0"]
}

resource "aws_security_group" "inline" {
  name   = "example-inline"
  vpc_id = "vpc-00000000000000001"
  ingress {
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    cidr_blocks = ["10.0.0.0/8"]
  }
  ingress {
    protocol         = "tcp"
    from_port        = 3389
    to_port          = 3389
    ipv6_cidr_blocks = ["::/0"]
  }
}

resource "aws_lb" "unprotect" {
  name                       = "example-lb"
  internal                   = true
  load_balancer_type         = "application"
  subnets                    = ["subnet-00000000000000001", "subnet-00000000000000002"]
  enable_deletion_protection = false
}

resource "aws_ebs_volume" "cbd" {
  availability_zone = "ap-northeast-1c"
  size              = 10
  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_sqs_queue" "renamed" {
  name = "example-queue"
}

moved {
  from = aws_sqs_queue.original
  to   = aws_sqs_queue.renamed
}
