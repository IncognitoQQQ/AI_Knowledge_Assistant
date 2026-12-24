"""Semantic color tokens for the light and dark application themes."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ThemePalette:
    """Colors shared by the app's reusable UI components."""

    background: str
    surface: str
    surface_alt: str
    border: str
    text: str
    muted_text: str
    subtle_text: str
    accent: str
    accent_surface: str


LIGHT_PALETTE = ThemePalette(
    background="#F6F7F9",
    surface="#FFFFFF",
    surface_alt="#F0F2F5",
    border="#E3E6EB",
    text="#17191D",
    muted_text="#666D78",
    subtle_text="#9299A3",
    accent="#356FE5",
    accent_surface="#E9F0FF",
)

DARK_PALETTE = ThemePalette(
    background="#111111",
    surface="#171717",
    surface_alt="#1D1D1D",
    border="#2D2D2D",
    text="#F5F5F5",
    muted_text="#9B9B9B",
    subtle_text="#707070",
    accent="#82AFFF",
    accent_surface="#1A2B43",
)


def get_palette(is_dark: bool) -> ThemePalette:
    """Return the semantic color tokens for the selected theme."""
    return DARK_PALETTE if is_dark else LIGHT_PALETTE
