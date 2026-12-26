from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

# The only allergen labels used in the dataset
ALLERGENS = {"peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"}

# Everyday words people use for them
ALLERGEN_WORDS = {
    "peanuts": ["peanut"],
    "nut": ["peanut", "tree_nut"],  # unclear, so avoid both
    "nuts": ["peanut", "tree_nut"],
    "tree_nuts": ["tree_nut"],
    "cashew": ["tree_nut"],
    "almond": ["tree_nut"],
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "wheat": ["gluten"],
    "soya": ["soy"],
    "eggs": ["egg"],
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
    "crab": ["shellfish"],
}

# City centres, used when we don't know the exact delivery location
CITIES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


def clean_allergens(values: list[str]) -> list[str]:
    result = set()
    for value in values:
        word = value.strip().lower().replace(" ", "_").replace("-", "_")
        if not word:
            continue
        if word in ALLERGENS:
            result.add(word)
        elif word in ALLERGEN_WORDS:
            result.update(ALLERGEN_WORDS[word])
        else:
            # Never ignore an allergy we can't check
            raise ValueError(
                f"We can't check for '{value}'. Supported: {sorted(ALLERGENS)}"
            )
    return sorted(result)


def clean_city(value: str) -> str:
    city = value.strip().title()
    city = {"Bangalore": "Bengaluru", "New Delhi": "Delhi"}.get(city, city)
    if city not in CITIES:
        raise ValueError(f"Twiggy delivers only in: {', '.join(CITIES)}")
    return city


class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: Annotated[list[str], AfterValidator(clean_allergens)] = []
    city: Annotated[str, AfterValidator(clean_city)]
    address: str = Field(default="City centre", min_length=1, max_length=200)
    budget: int = Field(default=2000, gt=0, le=100_000)