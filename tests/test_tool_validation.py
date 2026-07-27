from app import app


def test_execute_robot_tool_rejects_unknown_tool():
    client = app.test_client()
    response = client.post('/api/execute-robot-tool', json={'tool': 'unknown', 'arguments': {}})
    assert response.status_code == 400
    assert response.get_json()['status'] == 'error'
