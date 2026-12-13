export function renderAutomap(
    ctx,
    grid,
    player,
    objects,
    target
) {
    const W = ctx.canvas.width;
    const H = ctx.canvas.height;

    const rows = grid.length;
    const columns = grid[0].length;

    const scale = Math.max(1, Math.min(
        (W - 80) / columns,
        (H - 120) / rows,
        64
    ));

    const ox = (W - columns * scale) / 2;
    const oy = (H - rows * scale) / 2;

    ctx.save();

    ctx.fillStyle = "#0a100d";
    ctx.fillRect(0, 0, W, H);

    const colours = {
        0: "#1b251e",
        1: "#536458",
        2: "#80b49b",
        3: "#796344",
        4: "#6c5039",
        5: "#829083"
    };

    // Architectural floor plan.

    for (let y = 0; y < rows; y++) {
        for (let x = 0; x < columns; x++) {
            ctx.fillStyle =
                colours[grid[y][x]] || "#536458";

            ctx.fillRect(
                ox + x * scale,
                oy + y * scale,
                Math.max(1, scale - 1),
                Math.max(1, scale - 1)
            );
        }
    }

    // Interactive doors and readable manuscripts.

    ctx.font = "11px monospace";
    ctx.textAlign = "center";

    objects.forEach((object, index) => {
        const x = ox + object.x * scale;
        const y = oy + object.y * scale;

        const radius = Math.max(
            3, Math.min(9, scale * 0.4)
        );

        ctx.fillStyle =
            object === target ? "#ffffff" :
            object.type === "door" ? "#9ed6b4" :
            object.exhibition ? "#d5b878" :
            "#e4d7a0";

        ctx.fillRect(
            x - radius,
            y - radius,
            radius * 2,
            radius * 2
        );

        ctx.fillStyle = "#101711";

        if (scale >= 15) {
            ctx.fillText(
                String(index + 1),
                x,
                y + 4
            );
        }
    });

    // Observer position and orientation.

    const px = ox + player.x * scale;
    const py = oy + player.y * scale;

    ctx.strokeStyle = "#f4df9f";
    ctx.lineWidth = 2;

    ctx.beginPath();
    ctx.moveTo(px, py);

    ctx.lineTo(
        px + Math.cos(player.angle) * scale * 1.2,
        py + Math.sin(player.angle) * scale * 1.2
    );

    ctx.stroke();

    ctx.fillStyle = "#f4df9f";
    ctx.beginPath();

    ctx.arc(
        px,
        py,
        Math.max(3, scale * 0.18),
        0,
        Math.PI * 2
    );

    ctx.fill();

    // Map legend.

    const legend = [
        ["#80b49b", "Doorway"],
        ["#e4d7a0", "Collection manuscript"],
        ["#d5b878", "Exhibited manuscript"],
        ["#796344", "Decorative shelving"],
        ["#829083", "Column"],
        ["#f4df9f", "Observer"]
    ];

    ctx.font = "12px monospace";
    ctx.textAlign = "left";

    let lx = 20;
    let ly = H - 44;

    for (const [colour, label] of legend) {
        const width = ctx.measureText(label).width + 36;

        if (lx + width > W - 20 && lx > 20) {
            lx = 20;
            ly += 20;
        }

        ctx.fillStyle = colour;
        ctx.fillRect(lx, ly - 10, 10, 10);

        ctx.fillStyle = "#c7d8ce";
        ctx.fillText(label, lx + 16, ly);

        lx += width;
    }

    ctx.restore();
}
