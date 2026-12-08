from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _check_image_url(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if value.startswith("//") or not value.startswith(("https://", "http://", "/")):
        raise ValueError("image_url must start with http://, https:// or /")
    return value


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=5)
    price: float = Field(ge=0)
    category: str = Field(min_length=2, max_length=100)
    initial_stock: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=10, ge=0)
    brand: str | None = Field(default=None, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)
    mrp: float | None = Field(default=None, ge=0)
    warranty_months: int | None = Field(default=None, ge=0, le=120)
    specs: dict[str, str] = Field(default_factory=dict, max_length=30)
    highlights: list[str] = Field(default_factory=list, max_length=10)

    _image = field_validator("image_url")(_check_image_url)

    @model_validator(mode="after")
    def mrp_not_below_price(self):
        if self.mrp is not None and self.mrp < self.price:
            raise ValueError("mrp cannot be lower than price")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Nova Test 5G (8 GB RAM, 128 GB) Mobile Phone",
                "description": "Sample product used for API testing.",
                "price": 29999,
                "mrp": 34999,
                "category": "Smartphones",
                "brand": "Nova",
                "initial_stock": 20,
                "reorder_level": 5,
                "specs": {"RAM": "8 GB", "Storage": "128 GB"},
                "highlights": ["Sample highlight"],
            }
        }
    )


class ProductUpdate(BaseModel):
    """Only send the fields that change."""
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=5)
    price: float | None = Field(default=None, ge=0)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    brand: str | None = Field(default=None, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)
    mrp: float | None = Field(default=None, ge=0)
    warranty_months: int | None = Field(default=None, ge=0, le=120)
    specs: dict[str, str] | None = Field(default=None, max_length=30)
    highlights: list[str] | None = Field(default=None, max_length=10)

    _image = field_validator("image_url")(_check_image_url)


class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    price: float
    category: str
    is_active: bool
    is_demo: bool
    quantity: int
    stock_status: str
    # Catalog fields (defaults keep old cached entries valid)
    brand: str | None = None
    subcategory: str | None = None
    image_url: str | None = None
    mrp: float | None = None
    discount_percent: int = 0
    rating: float | None = None
    rating_count: int = 0
    warranty_months: int | None = None
    specs: dict[str, str] = {}
    highlights: list[str] = []


class ProductListOut(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class FacetItem(BaseModel):
    name: str
    count: int


class FacetsOut(BaseModel):
    categories: list[FacetItem]
    brands: list[FacetItem]
    subcategories: list[FacetItem]
    price_min: float | None
    price_max: float | None
class ProductHit(ProductOut):
    similarity: float