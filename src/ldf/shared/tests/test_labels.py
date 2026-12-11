from ldf.shared import estimator_gloss, estimator_label


def test_estimator_label_renames_only_the_code_names_that_say_book():
    assert estimator_label("book-factor") == "portfolio-factor"
    assert estimator_label("oracle-status-book") == "oracle-status-portfolio"
    assert estimator_label("known-count") == "known-count"


def test_estimator_gloss_gives_the_code_name_beside_a_changed_label():
    assert estimator_gloss("book-factor") == "`portfolio-factor` (`book-factor` in the code)"
    assert estimator_gloss("status") == "`status`"
