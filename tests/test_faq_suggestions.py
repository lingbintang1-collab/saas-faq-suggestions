import sys

sys.path.insert(0, "src")
from faq_suggestions import FaqSuggestionService, SuggestionRequest


class FakeGateway:
    def embed(self, text):
        return [1.0, 0.0]

    def query(self, collection, embedding, tenant_id, stage):
        assert (collection, tenant_id, stage) == ("saas-faq", "acme", "admin")
        return [
            {"score": 0.62, "metadata": {"title": "Workspace basics"}},
            {"score": 0.94, "metadata": {"title": "Deactivate a team member"}},
        ]


def test_admin_question_puts_member_deactivation_first():
    service = FaqSuggestionService(FakeGateway())
    matches = service.suggest(SuggestionRequest("acme", "admin", "remove a former teammate"))
    assert matches[0]["metadata"]["title"] == "Deactivate a team member"

