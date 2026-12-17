output "url" {
  description = "Address to open."
  value       = local.public_url
}

output "sign_in_host" {
  description = "Where people without a session must arrive."
  value       = "${aws_cognito_user_pool_domain.app.domain}.auth.${var.region}.amazoncognito.com"
}

output "private_addresses" {
  description = "Addresses that must not answer from the internet."
  value = {
    load-balancer = "${aws_lb.app.dns_name}:80"
    database      = "${aws_db_instance.app.address}:5432"
  }
}
