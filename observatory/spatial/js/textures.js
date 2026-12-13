const SIZE = 128;

function surface() {
    const canvas = document.createElement("canvas");
    canvas.width = SIZE;
    canvas.height = SIZE;

    return {
        canvas,
        ctx: canvas.getContext("2d")
    };
}

function randomGenerator(seed) {
    return () => {
        seed = (
            Math.imul(1664525, seed) + 1013904223
        ) >>> 0;

        return seed / 4294967296;
    };
}

function grain(ctx, random, amount = 12) {
    const image = ctx.getImageData(0, 0, SIZE, SIZE);
    const pixels = image.data;

    for (let i = 0; i < pixels.length; i += 4) {
        const delta = (random() - 0.5) * amount;

        for (let channel = 0; channel < 3; channel++) {
            pixels[i + channel] += delta;
        }
    }

    ctx.putImageData(image, 0, 0);
}

function masonry() {
    const {canvas, ctx} = surface();
    const random = randomGenerator(1024);

    ctx.fillStyle = "#29332e";
    ctx.fillRect(0, 0, SIZE, SIZE);

    for (let row = 0; row < 8; row++) {
        const offset = row % 2 ? -16 : 0;

        for (let col = -1; col < 5; col++) {
            const x = col * 32 + offset;
            const y = row * 16;
            const shade = 60 + Math.floor(random() * 22);

            ctx.fillStyle =
                `rgb(${shade},${shade+9},${shade+3})`;

            ctx.fillRect(x+1, y+1, 30, 14);

            ctx.fillStyle = "#ffffff12";
            ctx.fillRect(x+1, y+1, 30, 1);

            ctx.fillStyle = "#00000030";
            ctx.fillRect(x+1, y+14, 30, 1);
        }
    }

    grain(ctx, random, 18);

    return canvas;
}

function timber() {
    const {canvas, ctx} = surface();
    const random = randomGenerator(2048);

    ctx.fillStyle = "#493b2c";
    ctx.fillRect(0, 0, SIZE, SIZE);

    for (let i = 0; i < 500; i++) {
        const x = random() * SIZE;
        const y = random() * SIZE;

        ctx.strokeStyle = random() > 0.5
            ? "#c6a47418"
            : "#160e0825";

        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(
            x + (random()-0.5)*3,
            y + random()*45
        );
        ctx.stroke();
    }

    grain(ctx, random);

    return canvas;
}

function bookshelf() {
    const {canvas, ctx} = surface();
    const random = randomGenerator(4096);

    ctx.drawImage(timber(), 0, 0);

    const palette = [
        "#713f35",
        "#425c4d",
        "#4a5269",
        "#897448",
        "#5b3f50",
        "#67665b",
        "#344c50"
    ];

    for (let shelf = 0; shelf < 4; shelf++) {
        const top = shelf * 32;

        ctx.fillStyle = "#151b17";
        ctx.fillRect(5, top+3, 118, 25);

        let x = 7;

        while (x < 120) {
            const width = Math.min(
                4 + Math.floor(random()*9),
                121-x
            );

            const height =
                15 + Math.floor(random()*10);

            const y = top+28-height;

            ctx.fillStyle = palette[
                Math.floor(random()*palette.length)
            ];

            ctx.fillRect(x, y, width-1, height);

            ctx.fillStyle = "#ffffff22";
            ctx.fillRect(x, y, 1, height);

            if (width > 5) {
                ctx.fillStyle = "#b7a16b";
                ctx.fillRect(x+1, y+3, width-3, 1);
                ctx.fillRect(x+1, y+height-4, width-3, 1);
            }

            x += width;
        }

        ctx.fillStyle = "#806447";
        ctx.fillRect(0, top+28, SIZE, 3);

        ctx.fillStyle = "#211b14";
        ctx.fillRect(0, top+31, SIZE, 1);
    }

    grain(ctx, random, 9);

    return canvas;
}

function doorway() {
    const {canvas, ctx} = surface();

    ctx.drawImage(timber(), 0, 0);

    ctx.fillStyle = "#a08c5b";
    ctx.fillRect(5, 4, 118, 124);

    ctx.fillStyle = "#263d32";
    ctx.fillRect(9, 8, 110, 120);

    const gradient = ctx.createLinearGradient(
        0, 0, SIZE, 0
    );

    gradient.addColorStop(0, "#17271f");
    gradient.addColorStop(0.5, "#527563");
    gradient.addColorStop(1, "#17271f");

    ctx.fillStyle = gradient;
    ctx.fillRect(14, 13, 100, 115);

    ctx.fillStyle = "#c1ad76";
    ctx.fillRect(15, 14, 98, 2);
    ctx.fillRect(15, 14, 2, 114);
    ctx.fillRect(111, 14, 2, 114);

    ctx.fillStyle = "#b8d8c3";
    ctx.fillRect(48, 22, 32, 4);

    return canvas;
}


function column() {
    const {canvas,ctx} = surface();
    const random = randomGenerator(8192);

    const gradient = ctx.createLinearGradient(
        0,0,SIZE,0
    );

    gradient.addColorStop(0,"#303a34");
    gradient.addColorStop(0.2,"#69776b");
    gradient.addColorStop(0.5,"#8a9587");
    gradient.addColorStop(0.8,"#536056");
    gradient.addColorStop(1,"#26312b");

    ctx.fillStyle = gradient;
    ctx.fillRect(0,0,SIZE,SIZE);

    for (let x=12;x<SIZE-8;x+=16) {
        ctx.fillStyle = "#00000035";
        ctx.fillRect(x,14,4,SIZE-28);

        ctx.fillStyle = "#ffffff18";
        ctx.fillRect(x+4,14,2,SIZE-28);
    }

    for (const y of [0,8,112,120]) {
        ctx.fillStyle = "#59675b";
        ctx.fillRect(0,y,SIZE,6);

        ctx.fillStyle = "#a1ac98";
        ctx.fillRect(0,y,SIZE,1);
    }

    grain(ctx,random,12);

    return canvas;
}

export function createTextures() {
    return new Map([
        [1, masonry()],
        [2, doorway()],
        [3, bookshelf()],
        [4, timber()],
        [5, column()]
    ]);
}
