from volt.ai.prompt_builder import PromptBuilder


def test_prompt_builder_includes_live_context_tools_history_and_knowledge():
    prompt = PromptBuilder().build(
        'Base instructions', robot_state={'state': 'moving'}, user_role='student', history='user: hello',
        tools=[{'name': 'move_robot', 'description': 'Move safely'}],
        knowledge=[{'source': 'guide.pdf', 'text': 'Network lab is on floor two'}],
    )
    assert 'moving' in prompt
    assert 'student' in prompt
    assert 'move_robot: Move safely' in prompt
    assert 'guide.pdf: Network lab is on floor two' in prompt
