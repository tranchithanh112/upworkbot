from upworkbot.ai.client import parse_proposal


class TestParseProposal:
    def test_parses_formatted_response(self):
        text = (
            "COVER_LETTER:\n"
            "I can write your ML article with SEO optimization.\n\n"
            "BID_AMOUNT:\n"
            "150"
        )
        cover, bid = parse_proposal(text, 200.0)
        assert "ML article" in cover
        assert bid == 150.0

    def test_parses_bid_with_dollar_sign(self):
        text = "COVER_LETTER:\nGreat project.\n\nBID_AMOUNT:\n$175"
        cover, bid = parse_proposal(text, 200.0)
        assert bid == 175.0

    def test_fallback_when_no_format(self):
        text = "I'd love to write this article for you. I have experience in ML."
        cover, bid = parse_proposal(text, 200.0)
        assert cover == text
        assert bid == 200.0

    def test_fallback_budget_none(self):
        text = "Just some text without format"
        cover, bid = parse_proposal(text, None)
        assert bid == 50.0
