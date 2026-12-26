from fastapi.routing import APIRoute

from backend.main import app

OPERATIONS = {
    "health",
    "list_claims",
    "get_claim",
    "get_policy",
    "get_claim_history",
    "get_policy_wording",
    "get_instructions",
    "list_handlers",
    "start_claim",
    "release_claim",
    "list_steps",
    "add_step",
    "decide_claim",
    "pay_claim",
    "sign_off_claim",
}


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_every_operation_has_an_id_and_a_one_line_docstring():
    routes = [route for route in app.routes if isinstance(route, APIRoute)]
    assert {route.operation_id for route in routes} == OPERATIONS
    for route in routes:
        assert route.endpoint.__doc__
        assert "\n" not in route.endpoint.__doc__


def test_no_operation_has_optional_inputs():
    schema = app.openapi()
    for path in schema["paths"].values():
        for operation in path.values():
            for parameter in operation.get("parameters", []):
                assert parameter["required"]
            if body := operation.get("requestBody"):
                assert body["required"]
                name = body["content"]["application/json"]["schema"]["$ref"]
                model = schema["components"]["schemas"][name.split("/")[-1]]
                assert set(model["required"]) == set(model["properties"])
