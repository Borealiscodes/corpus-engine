export function renderAutomap(
    ctx,
    grid,
    player,
    objects,
    target
) {
    const W = ctx.canvas.width;
    const H = ctx.canvas.height;

    const size = grid.length;

    const scale = Math.min(
        (W-80)/size,
        (H-120)/size,
        64
    );

    const ox = (W-size*scale)/2;
    const oy = (H-size*scale)/2;

    ctx.fillStyle = "#0a100d";
    ctx.fillRect(0,0,W,H);

    const colours = {
        0: "#1b251e",
        1: "#536458",
        2: "#80b49b",
        3: "#a18a5c",
        4: "#6c5039"
    };

    for (let y=0; y<size; y++) {
        for (let x=0; x<size; x++) {
            ctx.fillStyle =
                colours[grid[y][x]] || "#536458";

            ctx.fillRect(
                ox+x*scale,
                oy+y*scale,
                scale-1,
                scale-1
            );
        }
    }

    ctx.font = "11px monospace";
    ctx.textAlign = "center";

    objects.forEach((object,index) => {
        const x = ox+object.x*scale;
        const y = oy+object.y*scale;

        ctx.fillStyle = "#101711";
        ctx.fillRect(x-9,y-9,18,18);

        ctx.fillStyle = object === target
            ? "#ffffff"
            : "#d1ddce";

        ctx.fillText(String(index+1),x,y+4);
    });

    const px = ox+player.x*scale;
    const py = oy+player.y*scale;

    ctx.strokeStyle = "#e8d5a0";
    ctx.lineWidth = 2;

    ctx.beginPath();
    ctx.moveTo(px,py);

    ctx.lineTo(
        px+Math.cos(player.angle)*scale*0.9,
        py+Math.sin(player.angle)*scale*0.9
    );

    ctx.stroke();

    ctx.fillStyle = "#f4df9f";
    ctx.beginPath();
    ctx.arc(px,py,Math.max(4,scale*0.15),0,Math.PI*2);
    ctx.fill();

    ctx.lineWidth = 1;
}
