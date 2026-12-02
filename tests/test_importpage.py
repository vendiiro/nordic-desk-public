from nordic_desk.views.importpage import import_page


def test_page_has_three_steps_and_privacy_note():
    h = import_page()
    assert "Bring your own holdings" in h and h.count("imp-step") >= 3
    assert "not investment advice" in h.lower() and "git-ignored" in h
    assert 'aria-current="page">Import' in h


def test_page_posts_to_import_api_with_desk_header():
    h = import_page()
    assert "/api/import" in h and "X-Desk" in h
