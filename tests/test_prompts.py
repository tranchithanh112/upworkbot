from upworkbot.ai.prompts import (
    DELIVERABLE_USER_TEMPLATE,
    PROPOSAL_USER_TEMPLATE,
)


class TestProposalTemplate:
    def test_formats_all_fields(self):
        result = PROPOSAL_USER_TEMPLATE.format(
            title="Write Blog Post",
            description="Need 1000 word article about AI",
            budget=200,
            budget_type="fixed",
            skills="Content Writing, SEO",
            client_country="United States",
        )
        assert "Write Blog Post" in result
        assert "1000 word article" in result
        assert "$200" in result
        assert "fixed" in result
        assert "Content Writing, SEO" in result
        assert "United States" in result

    def test_handles_na_values(self):
        result = PROPOSAL_USER_TEMPLATE.format(
            title="Job",
            description="Desc",
            budget="N/A",
            budget_type="N/A",
            skills="N/A",
            client_country="N/A",
        )
        assert "N/A" in result


class TestDeliverableTemplate:
    def test_formats_all_fields(self):
        result = DELIVERABLE_USER_TEMPLATE.format(
            title="Blog Post",
            description="Write about AI trends",
            budget=300,
            proposal="I'll write a comprehensive article...",
        )
        assert "Blog Post" in result
        assert "AI trends" in result
        assert "$300" in result
        assert "comprehensive article" in result
