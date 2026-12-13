import {materialHeight} from "./geometry.js";

export function traceRay(
    grid,
    player,
    angle,
    geometry
) {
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

    const hits = [];

    const limit =
        grid.length + grid[0].length + 16;

    for (let i=0; i<limit; i++) {
        let distance;
        let side;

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

        const exit = Math.min(sideX,sideY);

        const material = grid[my]?.[mx] ?? 1;

        if (!material) continue;

        const height = materialHeight(
            material,geometry
        );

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

        hits.push({
            distance,
            exit,
            side,
            material,
            height,
            textureU,
            mx,
            my
        });

        if (height >= geometry.ceilingHeight)
            break;
    }

    return hits;
}
