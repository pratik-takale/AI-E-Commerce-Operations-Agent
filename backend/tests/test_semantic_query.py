from types import SimpleNamespace

from app.utils.product_text import product_text
from app.utils.semantic_query import descriptive_terms, find_brand, split_compare_names


def test_plain_searches_have_no_descriptive_terms():
    assert descriptive_terms("Show me phones under 15000") == []
    assert descriptive_terms("cheapest laptop") == []
    assert descriptive_terms("Show me Nova phones", ["Nova"]) == []


def test_descriptive_terms():
    assert descriptive_terms("Show me laptops for gaming") == ["gaming"]
    assert descriptive_terms("good laptop for video editing") == ["video", "editing"]
    assert descriptive_terms("phones with good camera") == ["camera"]


def test_find_brand():
    assert find_brand("show me nova phones", ["Nova", "Zenix"]) == "Nova"
    assert find_brand("show me phones", ["Nova"]) is None


def test_split_compare_names():
    assert split_compare_names("Compare Nova Pro vs Zenix Pro") == ["Nova Pro", "Zenix Pro"]
    assert split_compare_names("compare nova pro with zenix pro and orbit pro") == [
        "nova pro", "zenix pro", "orbit pro"]
    assert split_compare_names("What is the difference between Nova Lite and Zenix Lite?") == [
        "Nova Lite", "Zenix Lite"]
    assert split_compare_names("Which is better, Nova Pro or Zenix Pro?") == ["Nova Pro", "Zenix Pro"]


def test_product_text_contains_the_important_parts():
    product = SimpleNamespace(
        name="Nova Gaming Laptop", brand="Nova", category="Laptops", subcategory="Laptops",
        description="A sample laptop.", highlights=["8 GB dedicated graphics"], specs={"RAM": "16 GB"},
    )
    text = product_text(product)
    assert "Nova Gaming Laptop." in text and "Brand: Nova." in text
    assert "Category: Laptops." in text and "RAM: 16 GB" in text and "graphics" in text
    assert len(text) <= 1500