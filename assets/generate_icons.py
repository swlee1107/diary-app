#!/usr/bin/env python3
"""Generate PNG and ICO icons from SVG."""

import sys
from pathlib import Path

def generate_icons():
    """Generate icon files using cairosvg if available."""
    try:
        import cairosvg
    except ImportError:
        print("cairosvg not installed. Install with: pip install cairosvg")
        print("Or manually convert assets/icon.svg to PNG/ICO")
        return False
    
    svg_path = Path(__file__).parent / "icon.svg"
    assets_dir = Path(__file__).parent
    
    # Generate PNG sizes
    sizes = [16, 32, 48, 64, 128, 256]
    for size in sizes:
        png_path = assets_dir / f"icon_{size}.png"
        cairosvg.svg2png(
            url=str(svg_path),
            write_to=str(png_path),
            output_width=size,
            output_height=size
        )
        print(f"Generated {png_path}")
    
    # Generate main icon.png (64x64)
    main_png = assets_dir / "icon.png"
    cairosvg.svg2png(
        url=str(svg_path),
        write_to=str(main_png),
        output_width=64,
        output_height=64
    )
    print(f"Generated {main_png}")
    
    # Generate ICO for Windows
    try:
        from PIL import Image
        images = []
        for size in [16, 32, 48, 64]:
            img = Image.open(assets_dir / f"icon_{size}.png")
            images.append(img)
        
        ico_path = assets_dir / "icon.ico"
        images[0].save(
            ico_path,
            format='ICO',
            sizes=[(img.width, img.height) for img in images],
            append_images=images[1:]
        )
        print(f"Generated {ico_path}")
    except ImportError:
        print("PIL/Pillow not installed. Skipping ICO generation.")
        print("Install with: pip install pillow")
    
    return True

if __name__ == "__main__":
    generate_icons()