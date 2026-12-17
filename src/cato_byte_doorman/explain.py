"""Describe a Terraform plan in plain words."""

# Each topic with its meaning, and the start of the names of its resources. The first match wins.
TOPICS = [
    (
        "Database",
        "PostgreSQL, without a public address.",
        (
            "azurerm_postgresql",
            "aws_db_",
            "google_sql_",
        ),
    ),
    (
        "Sign-in",
        "Who can enter, and with which role.",
        (
            "azuread_",
            "aws_cognito_",
            "google_iap_",
            "google_project_service_identity",
        ),
    ),
    (
        "Secrets and rights",
        "Each part gets its own identity, and only the rights that it needs.",
        (
            "azurerm_user_assigned_identity",
            "aws_secretsmanager_",
            "aws_iam_",
            "google_secret_manager_",
            "google_service_account",
            "google_cloud_run_v2_service_iam_member",
        ),
    ),
    (
        "Front door",
        "The only address that the internet can reach.",
        (
            "aws_cloudfront_",
            "aws_lb",
        ),
    ),
    (
        "Containers",
        "The gateway and your application.",
        (
            "azurerm_container_app",
            "azurerm_log_analytics_workspace",
            "aws_ecs_",
            "aws_cloudwatch_log_group",
            "google_cloud_run_v2_service",
        ),
    ),
    (
        "Private network",
        "Where the application and the database talk to each other.",
        (
            "azurerm_resource_group",
            "azurerm_virtual_network",
            "azurerm_subnet",
            "azurerm_private_",
            "aws_vpc",
            "aws_internet_gateway",
            "aws_subnet",
            "aws_eip",
            "aws_nat_gateway",
            "aws_route_table",
            "aws_security_group",
            "aws_service_discovery_",
            "google_compute_",
            "google_service_networking_connection",
            "google_project_service",
        ),
    ),
    ("Names", "Random names, so that nobody else has the same.", ("random_",)),
]
OTHER = ("Other", "Doorman does not know these resources: read them in the Terraform files.")

DATABASES = {
    "azurerm_postgresql_flexible_server",
    "azurerm_postgresql_flexible_server_database",
    "aws_db_instance",
    "google_sql_database_instance",
    "google_sql_database",
}


def explain(plan):
    """Turn the JSON of `terraform show` into counts, topics and warnings."""
    changes = [
        {
            "action": name_action(change["change"]["actions"]),
            "address": change["address"],
            "type": change["type"],
        }
        for change in plan.get("resource_changes", [])
        if change["mode"] == "managed" and change["change"]["actions"] != ["no-op"]
    ]
    topics = {}
    for change in changes:
        title, meaning = find_topic(change["type"])
        topic = topics.setdefault(title, {"title": title, "meaning": meaning, "changes": []})
        topic["changes"].append({"action": change["action"], "address": change["address"]})

    actions = [change["action"] for change in changes]
    return {
        "create": actions.count("create") + actions.count("replace"),
        "update": actions.count("update"),
        "delete": actions.count("delete") + actions.count("replace"),
        "topics": list(topics.values()),
        "warnings": find_warnings(changes),
    }


def name_action(actions):
    return "replace" if len(actions) == 2 else actions[0]


def find_topic(kind):
    for title, meaning, prefixes in TOPICS:
        if kind.startswith(prefixes):
            return title, meaning
    return OTHER


def find_warnings(changes):
    warnings = []
    if any(
        change["type"] in DATABASES and change["action"] in ("delete", "replace")
        for change in changes
    ):
        warnings.append("The database and all its data will be deleted. Nobody can undo this.")
    if any(change["action"] == "replace" for change in changes):
        warnings.append("Some parts will be deleted, then created again: expect an interruption.")
    return warnings
