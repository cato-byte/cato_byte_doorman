# Two containers on Fargate: the gateway and the application. Each one has its own role, which can
# only read its own secret.

locals {
  words = {
    "{database_host}" = aws_db_instance.app.address
    "{database_name}" = aws_db_instance.app.db_name
    "{database_user}" = aws_db_instance.app.username
    "{issuer}"        = local.issuer
    "{audience}"      = aws_cognito_user_pool_client.gateway.id
  }
  app_environment = {
    for name, value in var.environment : name => join("", [
      # Cut the value into words and text, then replace the words.
      for part in regexall("\\{[a-z_]+\\}|[^{]+|\\{", value) : lookup(local.words, part, part)
    ])
  }
  containers = {
    application = {
      image       = var.image
      port        = var.port
      cpu         = var.memory * 256
      memory      = var.memory * 1024
      environment = local.app_environment
      secrets     = { (var.password_variable) = aws_secretsmanager_secret.database.arn }
    }
    gateway = {
      image  = var.gateway_image
      port   = 8000
      cpu    = 256
      memory = 512
      environment = {
        GATEWAY_PUBLIC_URL      = local.public_url
        GATEWAY_APP_URL         = "http://${aws_service_discovery_service.application.name}.${var.name}.internal:${var.port}"
        GATEWAY_ISSUER          = local.issuer
        GATEWAY_CLIENT_ID       = aws_cognito_user_pool_client.gateway.id
        GATEWAY_FORWARDED_TOKEN = "id_token" # the one that names the audience and the groups
      }
      secrets = { GATEWAY_CLIENT_SECRET = aws_secretsmanager_secret.gateway.arn }
    }
  }
}

resource "aws_ecs_cluster" "app" {
  name = var.name
}

resource "aws_cloudwatch_log_group" "container" {
  for_each          = local.containers
  name              = "/${var.name}/${each.key}"
  retention_in_days = 30
}

resource "aws_iam_role" "container" {
  for_each    = local.containers
  name_prefix = "${var.name}-${each.key}-"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "container" {
  for_each = local.containers
  name     = "start"
  role     = aws_iam_role.container[each.key].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = values(each.value.secrets)
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.container[each.key].arn}:*"
      },
    ]
  })
}

resource "aws_ecs_task_definition" "container" {
  for_each                 = local.containers
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.cpu
  memory                   = each.value.memory
  execution_role_arn       = aws_iam_role.container[each.key].arn

  container_definitions = jsonencode([{
    name         = each.key
    image        = each.value.image
    essential    = true
    portMappings = [{ containerPort = each.value.port }]
    environment  = [for name, value in each.value.environment : { name = name, value = value }]
    secrets      = [for name, secret in each.value.secrets : { name = name, valueFrom = secret }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.container[each.key].name
        awslogs-region        = var.region
        awslogs-stream-prefix = each.key
      }
    }
  }])
}

resource "aws_ecs_service" "container" {
  for_each        = local.containers
  name            = each.key
  cluster         = aws_ecs_cluster.app.id
  task_definition = aws_ecs_task_definition.container[each.key].arn
  launch_type     = "FARGATE"
  desired_count   = 1

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.door[each.key].id]
    assign_public_ip = false
  }

  # If the new version does not start, go back to the previous one.
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  dynamic "load_balancer" {
    for_each = each.key == "gateway" ? [1] : []
    content {
      target_group_arn = aws_lb_target_group.gateway.arn
      container_name   = "gateway"
      container_port   = 8000
    }
  }

  dynamic "service_registries" {
    for_each = each.key == "application" ? [1] : []
    content {
      registry_arn = aws_service_discovery_service.application.arn
    }
  }

  depends_on = [
    aws_lb_listener.app,
    aws_route_table_association.private,
    aws_iam_role_policy.container,
    aws_secretsmanager_secret_version.database,
    aws_secretsmanager_secret_version.gateway,
  ]
}

# A private name, so that the gateway finds the application.
resource "aws_service_discovery_private_dns_namespace" "app" {
  name = "${var.name}.internal"
  vpc  = aws_vpc.app.id
}

resource "aws_service_discovery_service" "application" {
  name = "application"
  dns_config {
    namespace_id = aws_service_discovery_private_dns_namespace.app.id
    dns_records {
      type = "A"
      ttl  = 10
    }
  }
}
