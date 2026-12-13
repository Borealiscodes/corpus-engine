import {FloorRenderer} from "./floors.js";
import {createTextures} from "./textures.js";

export const FOV = Math.PI / 3;

export function castRay(grid, player, angle) {
    const dx = Math.cos(angle);
    const dy = Math.sin(angle);

    let mx = Math.floor(player.x);
    let my = Math.floor(player.y);

    const deltaX = dx === 0
        ? Infinity : Math.abs(1/dx);

    const deltaY = dy === 0
        ? Infinity : Math.abs(1/dy);

    const sx = dx < 0 ? -1 : 1;
    const sy = dy < 0 ? -1 : 1;

    let sideX = dx === 0
        ? Infinity
        : (dx < 0
            ? player.x-mx
            : mx+1-player.x)*deltaX;

    let sideY = dy === 0
        ? Infinity
        : (dy < 0
            ? player.y-my
            : my+1-player.y)*deltaY;

    let distance = 0;
    let side = 0;
    let cell = 0;

    const limit = grid.length + grid[0].length + 16;

    for (let i = 0; i < limit; i++) {
        if (sideX < sideY) {
            distance = sideX;
            sideX += deltaX;
            mx += sx;
            side = 0;
        } else {
            distance = sideY;
            sideY += deltaY;
            my += sy;
            side = 1;
        }

        cell = grid[my]?.[mx] ?? 1;

        if (cell) break;
    }

    const coordinate = side === 0
        ? player.y + distance*dy
        : player.x + distance*dx;

    let textureU =
        coordinate - Math.floor(coordinate);

    if (
        (side === 0 && dx > 0) ||
        (side === 1 && dy < 0)
    ) {
        textureU = 1-textureU;
    }

    return {
        distance,
        side,
        cell,
        textureU,
        mx,
        my
    };
}

export class Raycaster {
    constructor(canvas) {
        this.canvas = canvas;
        this.ctx = canvas.getContext("2d");
        this.textures = createTextures();
        this.floor = new FloorRenderer();
        this.depth = new Float32Array(canvas.width);
    }

    render(grid, player, atmosphere = null) {
        const ctx = this.ctx;
        const W = this.canvas.width;
        const H = this.canvas.height;

        if (this.depth.length !== W) {
            this.depth = new Float32Array(W);
        }

        ctx.imageSmoothingEnabled = false;

        const ceiling = ctx.createLinearGradient(
            0, 0, 0, H/2
        );

        ceiling.addColorStop(0, "#0b100d");
        ceiling.addColorStop(1, "#344039");

        ctx.fillStyle = ceiling;
        ctx.fillRect(0, 0, W, H/2);

        const floor = ctx.createLinearGradient(
            0, H/2, 0, H
        );

        floor.addColorStop(0, "#34392e");
        floor.addColorStop(1, "#151a15");

        ctx.fillStyle = floor;
        ctx.fillRect(0, H/2, W, H/2);

        this.floor.render(
            ctx,player,FOV,atmosphere || {}
        );

        const focal = W / (2*Math.tan(FOV/2));

        for (let x = 0; x < W; x++) {
            const offset = Math.atan(
                (x-W/2)/focal
            );

            const hit = castRay(
                grid,
                player,
                player.angle+offset
            );

            const d = Math.max(
                0.01,
                hit.distance*Math.cos(offset)
            );

            this.depth[x] = d;

            const height = focal*1.25/d;
            const top = (H-height)/2;

            const texture =
                this.textures.get(hit.cell) ||
                this.textures.get(1);

            const tx = Math.min(
                texture.width-1,
                Math.floor(
                    hit.textureU*texture.width
                )
            );

            ctx.drawImage(
                texture,
                tx, 0,
                1, texture.height,
                x, top,
                1, height
            );

            const illumination = Math.max(
                0.18,
                1/(1+d*0.13)
            ) * (hit.side ? 0.78 : 1);

            ctx.fillStyle =
                `rgba(0,0,0,${1-illumination})`;

            ctx.fillRect(x, top, 1, height);
        }


        if (atmosphere?.tint) {
            ctx.save();
            ctx.globalCompositeOperation = "soft-light";
            ctx.globalAlpha = 0.24;
            ctx.fillStyle = atmosphere.tint;
            ctx.fillRect(0,0,W,H);
            ctx.restore();
        }

        return this.depth;
    }

    project(player, object) {
        const dx = object.x-player.x;
        const dy = object.y-player.y;

        const forward =
            dx*Math.cos(player.angle) +
            dy*Math.sin(player.angle);

        const lateral =
            -dx*Math.sin(player.angle) +
             dy*Math.cos(player.angle);

        if (forward <= 0) return null;

        const focal = this.canvas.width /
            (2*Math.tan(FOV/2));

        const x = this.canvas.width/2 +
            lateral*focal/forward;

        if (x < 0 || x >= this.canvas.width) {
            return null;
        }

        return {
            x,
            depth: forward,
            distance: Math.hypot(dx,dy),
            scale: focal/forward,
            angle: Math.atan2(lateral,forward)
        };
    }
}
