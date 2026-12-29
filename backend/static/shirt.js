// Draws a shirt in any colours, with a number and a name on the back, in the browser and as somebody types. This is the
// same as cloth.py, so change both or neither. The admin panel uses it, and so does the page for a new account on the site.
//
//   drawShirt(canvas, { body: "#0a7d3a", collar: "#ffffff", … }, { number: 12, name: "Andersson", font: '"Mona Sans"' })

window.drawShirt = (() => {
  const WIDTH = 600, HEIGHT = 631, COUNT = WIDTH * HEIGHT; // Pixels in shirt-layers.bin, from shirts.py
  // All lengths are in metres on the cloth, across from the middle of the back and up from the waist
  const PIXEL = 0.000788278 * 900 / WIDTH, SOFT = PIXEL * 1.1, PRINT_WIDTH = 0.44;
  const STRIPES = { stripes: 58, hoops: 52 };
  const FLAT = 660; // Pixels across the flat cloth that the letters are written on
  const SCALE = FLAT / PRINT_WIDTH;
  const layersAt = new URL("shirt-layers.bin" + new URL(document.currentScript.src).search, document.currentScript.src);

  // Light can be added and multiplied, but the numbers in a colour can not
  const linear = (color) => [1, 3, 5].map((i) => {
    const value = parseInt(color.slice(i, i + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  const STEPS = 4096, FROM_LINEAR = Uint8Array.from({ length: STEPS + 1 }, (_, i) => {
    const value = i / STEPS;
    return 255 * (value <= 0.0031308 ? value * 12.92 : 1.055 * value ** (1 / 2.4) - 0.055) + 0.5;
  });

  const contrast = (one, other) => {
    const [dark, light] = [one, other].map(linear).map(([r, g, b]) => 0.2126 * r + 0.7152 * g + 0.0722 * b).sort((a, b) => a - b);
    return (light + 0.05) / (dark + 0.05);
  };
  /** The number needs an outline if it is hard to see against one of the colours in the pattern */
  const outlineOf = ({ pattern, body, second, text }) => {
    if (!pattern) return null;
    const [worst, best] = [body, second].sort((a, b) => contrast(a, text) - contrast(b, text));
    return contrast(worst, text) < 3 ? best : null;
  };

  /** Each pixel is saved as how it differs from its neighbours, since that takes less room */
  async function load() {
    const packed = (await fetch(layersAt)).body.pipeThrough(new DecompressionStream("deflate"));
    const bytes = new Uint8Array(await new Response(packed).arrayBuffer());
    const plane = (i) => bytes.subarray(i * COUNT, (i + 1) * COUNT);
    const eachPixel = (look) => {
      for (let y = 0, i = 0; y < HEIGHT; y++) for (let x = 0; x < WIDTH; x++, i++) look(i, x > 0, y > 0);
    };
    const values = (i) => {
      const plain = plane(i);
      eachPixel((at, hasLeft, hasAbove) => {
        const left = hasLeft ? plain[at - 1] : 0, above = hasAbove ? plain[at - WIDTH] : 0;
        const corner = hasLeft && hasAbove ? plain[at - WIDTH - 1] : 0, guess = left + above - corner;
        const toLeft = Math.abs(guess - left), toAbove = Math.abs(guess - above), toCorner = Math.abs(guess - corner);
        plain[at] += toLeft <= toAbove && toLeft <= toCorner ? left : toAbove <= toCorner ? above : corner;
      });
      return plain;
    };
    const places = (i) => {
      const high = plane(i), low = plane(i + 1), whole = new Uint16Array(COUNT);
      eachPixel((at, hasLeft, hasAbove) => {
        const left = hasLeft ? whole[at - 1] : 0, above = hasAbove ? whole[at - WIDTH] : 0;
        const corner = hasLeft && hasAbove ? whole[at - WIDTH - 1] : 0;
        whole[at] = ((high[at] << 8 | low[at]) + left + above - corner) & 8191;
      });
      return whole;
    };
    const alpha = values(0), across = places(3), up = places(5), edges = plane(7);
    const map = (from, change) => Float32Array.from(from, change);
    const x = map(across, (value) => value / 8191 * 0.74 - 0.37), y = map(up, (value) => value / 8191 * 0.72 - 0.12);
    return {
      alpha, x, y,
      light: map(values(1), (value) => (value / 255 + 0.4) ** 2),
      shine: map(values(2), (value) => (value / 255 * 1.45 + 0.3) ** 2),
      collar: map(edges, (value) => (value >> 4) / 15),
      cuffs: map(edges, (value) => (value & 15) / 15),
      canPrint: plane(8),
      onSleeve: map(x, (value, i) => Math.abs(value) - (0.238 - Math.min(1, Math.max(0, (y[i] - 0.3) / 0.06)) * 0.038)),
      downSleeve: map(x, (value, i) => (Math.abs(value) - 0.172) * 0.6 - (y[i] - 0.47) * 0.8),
    };
  }

  /** Letters on a flat cloth. The pixels of the shirt look up what is on it where they are. */
  function print(bottom, top, write) {
    const canvas = document.createElement("canvas"), height = Math.round(SCALE * (top - bottom));
    canvas.width = FLAT;
    canvas.height = height;
    const pen = canvas.getContext("2d", { willReadFrequently: true });
    pen.fillStyle = pen.strokeStyle = "#fff";
    pen.lineJoin = "round";
    write(pen, height);
    const { data } = pen.getImageData(0, 0, FLAT, height);
    return { top, bottom, height, ink: Uint8Array.from({ length: FLAT * height }, (_, i) => data[i * 4 + 3]) };
  }
  const inkOf = ({ pen, outline, text, x, y }) => {
    if (outline) {
      pen.lineWidth = outline * 2 * SCALE;
      pen.strokeText(text, x, y);
    }
    pen.fillText(text, x, y);
  };
  const printNumber = (text, fontAt, numberHeight, outline) => print(0.402 - numberHeight - 0.03, 0.432, (pen, height) => {
    const measure = (size) => {
      pen.font = fontAt(size);
      const box = pen.measureText(text);
      return { left: box.actualBoundingBoxLeft, right: box.actualBoundingBoxRight, up: box.actualBoundingBoxAscent, down: box.actualBoundingBoxDescent };
    };
    const { left, right, up, down } = measure(100);
    const box = measure(100 * Math.min(numberHeight * SCALE / (up + down), 0.335 * SCALE / (left + right)));
    inkOf({ pen, outline, text, x: (FLAT + box.left - box.right) / 2, y: (height + box.up - box.down) / 2 });
  });
  const printName = (text, fontAt, isOutlined, outline) => print(0.425, 0.515, (pen, height) => {
    const spacing = (isOutlined ? 0.014 : 0.01) * SCALE, size = 0.052 * SCALE / 0.7;
    const widths = () => [...text].map((letter) => pen.measureText(letter).width);
    pen.font = fontAt(size);
    const width = widths().reduce((sum, each) => sum + each + spacing, -spacing), fit = Math.min(1, 0.33 * SCALE / width);
    pen.font = fontAt(size * fit);
    const y = (height + pen.measureText("H").actualBoundingBoxAscent) / 2, wide = widths();
    let x = (FLAT - width * fit) / 2;
    [...text].forEach((letter, i) => {
      inkOf({ pen, outline, text: letter, x, y });
      x += wide[i] + spacing * fit;
    });
  });

  function paint(canvas, shirt, layers, number, name, fontAt, numberHeight) {
    const { alpha, light, shine, x, y, collar, cuffs, canPrint, onSleeve, downSleeve } = layers;
    const { pattern, body, second, sleeves, stripe } = shirt;
    const outline = outlineOf(shirt), wide = (stripe || STRIPES[pattern] || 0) / 1000;
    const prints = [];
    const add = (printIt, thick) => {
      if (outline) prints.push([printIt(thick), linear(outline)]);
      prints.push([printIt(0), linear(shirt.text)]);
    };
    if (number) add((thick) => printNumber(number, fontAt, numberHeight, thick), 0.0062);
    if (name) add((thick) => printName(name, fontAt, !!outline, thick), 0.0046);

    const inside = (distance) => Math.min(1, Math.max(0, distance / SOFT + 0.5));
    const striped = (along) => {
      const place = along / wide;
      return inside(wide / 2 - Math.abs(place - 2 * Math.floor(place / 2) - 1) * wide);
    };
    const patterns = {
      stripes: (i) => striped(x[i]),
      hoops: (i) => striped((onSleeve[i] > 0 ? 0.4 - downSleeve[i] : y[i]) + 0.75 * wide),
      halves: (i) => inside(x[i]),
      band: (i) => onSleeve[i] < 0 ? inside(0.045 - Math.abs(y[i] - 0.33)) : 0,
      sash: (i) => onSleeve[i] < 0 ? inside(0.045 - Math.abs((y[i] - 0.25) * 0.8 + x[i] * 0.6)) : 0,
    };
    const parts = [
      pattern && [patterns[pattern], linear(second)], sleeves && [(i) => inside(onSleeve[i]), linear(sleeves)],
      shirt.cuffs && [(i) => cuffs[i], linear(shirt.cuffs)], [(i) => collar[i], linear(shirt.collar)],
    ].filter(Boolean);

    if (canvas.width !== WIDTH) Object.assign(canvas, { width: WIDTH, height: HEIGHT });
    const pen = canvas.getContext("2d"), picture = pen.createImageData(WIDTH, HEIGHT), pixels = picture.data;
    const ground = linear(body), color = [0, 0, 0];
    const mix = (other, amount) => {
      for (let c = 0; c < 3; c++) color[c] += (other[c] - color[c]) * amount;
    };
    for (let i = 0; i < COUNT; i++) {
      if (!alpha[i]) continue;
      for (let c = 0; c < 3; c++) color[c] = ground[c];
      for (const [amount, other] of parts) mix(other, amount(i));
      if (canPrint[i]) {
        for (const [{ top, bottom, height, ink }, other] of prints) {
          const row = (top - y[i]) / (top - bottom) * height - 0.5, column = (PRINT_WIDTH / 2 - x[i]) * SCALE - 0.5;
          if (row < 0 || column < 0 || row >= height - 1 || column >= FLAT - 1) continue;
          const r = Math.floor(row), c = Math.floor(column), dr = row - r, dc = column - c, at = r * FLAT + c;
          mix(other, ((ink[at] * (1 - dc) + ink[at + 1] * dc) * (1 - dr) + (ink[at + FLAT] * (1 - dc) + ink[at + FLAT + 1] * dc) * dr) / 255);
        }
      }
      for (let c = 0; c < 3; c++) {
        let value = color[c] * light[i] * 1.02 + shine[i] * 0.0408;
        if (value > 0.8) value /= 1 + (value - 0.8) * 0.55; // As a camera: strong light turns into white little by little
        pixels[i * 4 + c] = FROM_LINEAR[Math.floor(Math.min(1, value) * STEPS)];
      }
      pixels[i * 4 + 3] = alpha[i];
    }
    pen.putImageData(picture, 0, 0);
  }

  let layers;
  const latest = new WeakMap(); // Canvas -> what it is to show, since there can be many letters before the first shirt is ready
  /** `font` is the name of a font with narrow and heavy letters. It fails in a browser that is too old. */
  return async (canvas, shirt, { number = "", name = "", font, numberHeight = 0.255 }) => {
    const wanted = {};
    latest.set(canvas, wanted);
    const fontAt = (size) => `condensed 900 ${size}px ${font}`;
    const letters = name.toUpperCase();
    // A font can be in many files, and only those with the letters in the text are fetched
    const [loaded] = await Promise.all([layers ??= load(), document.fonts.load(fontAt(80), `${number}${letters}H`)]);
    if (latest.get(canvas) === wanted) paint(canvas, shirt, loaded, `${number}`, letters, fontAt, numberHeight);
  };
})();
