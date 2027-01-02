"""Create four fictitious product images. No external image downloads."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).with_name("sample_images")
SAMPLES = {
    "Glass Jar": ("glass-jar.png", ["AIRTIGHT GLASS JAR", "750 ML", "BAMBOO LID"]),
    "Cleaning Cloth": ("cleaning-cloth.png", ["MICROFIBRE CLOTH", "PACK OF 8", "40 X 40 CM"]),
    "Copper Bottle": ("copper-bottle.png", ["COPPER BOTTLE", "1 LITRE"]),
    "Cast Iron Pan": ("cast-iron-pan.png", []),
}

def font(size):
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)

def make_images():
    OUT.mkdir(exist_ok=True)
    for i, (name, (filename, lines)) in enumerate(SAMPLES.items()):
        img = Image.new("RGB", (900, 700), ["#e8f3f6", "#e7f2de", "#f4e2d5", "#f2eee5"][i])
        d = ImageDraw.Draw(img)
        d.rectangle((0, 585, 900, 700), fill="#a98f76")
        if i == 0:
            d.rounded_rectangle((260, 145, 640, 585), radius=40, fill="#adcfdb", outline="#5a91aa", width=7)
            d.rounded_rectangle((250, 110, 650, 185), radius=18, fill="#bc915a")
        elif i == 1:
            d.polygon([(190, 200), (690, 200), (755, 160), (255, 160)], fill="#73c17b")
            d.rectangle((190, 200, 690, 585), fill="#2e8052")
        elif i == 2:
            d.rounded_rectangle((325, 150, 575, 585), radius=75, fill="#c68043", outline="#915124", width=5)
            d.rounded_rectangle((355, 100, 545, 175), radius=15, fill="#914d29")
        else:
            d.ellipse((100, 210, 650, 570), fill="#252930", outline="#57585a", width=12)
            d.rounded_rectangle((610, 340, 845, 400), radius=22, fill="#303338")
        if lines:
            label = (245, 300, 650, 490)
            d.rounded_rectangle(label, radius=10, fill="#fffdf7", outline="#53616a", width=3)
            for j, line in enumerate(lines):
                f = font(30 if j == 0 else 27)
                box = d.textbbox((0, 0), line, font=f)
                d.text(((label[0]+label[2]-(box[2]-box[0]))/2, 325+j*45), line, font=f, fill="#213447")
        img.save(OUT / filename)

if __name__ == "__main__":
    make_images()
    print("Created four synthetic sample photos.")
