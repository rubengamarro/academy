"""Small helpers for reading from the terminal."""

# Algunas terminales de Windows cuelan este carácter invisible (BOM) al principio.
BOM = "\N{ZERO WIDTH NO-BREAK SPACE}"
EXIT_COMMANDS = {"/salir", "/exit"}


def read_line(prompt: str) -> str:
    """input() without surrounding spaces or a stray BOM."""
    # Primero el BOM: strip() no lo considera un espacio y no lo quitaría.
    return input(prompt).lstrip(BOM).strip()
