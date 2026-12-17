# PostgreSQL. Terraform creates its password and puts it directly in Secrets Manager: "ephemeral" and
# "write-only" values are never saved in the state.

ephemeral "random_password" "database" {
  length  = 40
  special = false
}

resource "aws_secretsmanager_secret" "database" {
  name_prefix             = "${var.name}-database-"
  recovery_window_in_days = 0 # `destroy` removes it at once
}

resource "aws_secretsmanager_secret_version" "database" {
  secret_id                = aws_secretsmanager_secret.database.id
  secret_string_wo         = ephemeral.random_password.database.result
  secret_string_wo_version = 1 # change both versions together to renew the password
}

resource "aws_db_subnet_group" "app" {
  name       = var.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "app" {
  identifier              = var.name
  engine                  = "postgres"
  engine_version          = "17"
  instance_class          = "db.t4g.micro"
  allocated_storage       = 20
  storage_encrypted       = true
  db_name                 = "app"
  username                = "app"
  password_wo             = ephemeral.random_password.database.result
  password_wo_version     = 1
  publicly_accessible     = false
  db_subnet_group_name    = aws_db_subnet_group.app.name
  vpc_security_group_ids  = [aws_security_group.door["database"].id]
  backup_retention_period = 7
  skip_final_snapshot     = true # `destroy` deletes the data: the tool warns about it
}
