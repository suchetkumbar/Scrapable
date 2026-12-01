"""Generic starting points for recipes. Each works on many sites and is meant to be tuned."""

from backend.app.schemas.datasets import RecipeField
from backend.app.schemas.recipes import RecipeTemplate

TEMPLATES: tuple[RecipeTemplate, ...] = (
    RecipeTemplate(
        key="articles",
        name="Articles and posts",
        description="Blogs, news sites and listing pages that wrap each entry in an <article> element.",
        item_selector="article",
        fields=[
            RecipeField(name="Title", selector="h1, h2, h3"),
            RecipeField(name="Link", selector="a[href]", attribute="href"),
            RecipeField(name="Published", selector="time", attribute="datetime"),
            RecipeField(name="Summary", selector="p"),
        ],
    ),
    RecipeTemplate(
        key="products",
        name="Product cards (schema.org)",
        description="Shops that mark products up with schema.org microdata (itemprop attributes).",
        item_selector='[itemtype*="schema.org/Product"]',
        fields=[
            RecipeField(name="Name", selector='[itemprop="name"]'),
            RecipeField(name="Price", selector='[itemprop="price"]'),
            RecipeField(name="Image", selector="img", attribute="src"),
            RecipeField(name="Link", selector="a[href]", attribute="href"),
        ],
    ),
    RecipeTemplate(
        key="table-rows",
        name="Table rows",
        description="Pages that present data in an HTML table. Adjust the columns to match.",
        item_selector="table tbody tr",
        fields=[
            RecipeField(name="Column 1", selector="td:nth-child(1)"),
            RecipeField(name="Column 2", selector="td:nth-child(2)"),
            RecipeField(name="Column 3", selector="td:nth-child(3)"),
        ],
    ),
    RecipeTemplate(
        key="links",
        name="Links in the main content",
        description="Every link inside <main>, with its text and address.",
        item_selector="main a[href]",
        fields=[
            RecipeField(name="Text"),
            RecipeField(name="Address", attribute="href"),
        ],
    ),
)
