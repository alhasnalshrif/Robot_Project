from volt.ai.planner import ToolPlanner
from volt.services.intent_service import IntentEngine


class KnowledgeStub:
    def search(self, query, limit=3):
        return [{'source': 'staff.txt', 'text': 'دكتور أحمد موجود في معمل الشبكات'}]


def test_planner_builds_multiple_deterministic_steps():
    planner = ToolPlanner(IntentEngine())
    locations = [{'id': 4, 'name': 'Lab 4', 'desc': 'Lab 4'}]
    steps = planner.plan('go to Lab 4 then read announcements then return home', locations)
    assert [step.tool for step in steps] == ['move_robot', 'get_announcements', 'return_robot']


def test_planner_searches_knowledge_before_staff_navigation():
    planner = ToolPlanner(IntentEngine())
    locations = [{'id': 7, 'name': 'معمل الشبكات', 'desc': 'Networks Lab'}]
    steps = planner.plan('خذني للدكتور أحمد', locations, KnowledgeStub())
    assert [step.tool for step in steps] == ['search_knowledge', 'move_robot']
    assert steps[-1].arguments == {'location_id': 7}
