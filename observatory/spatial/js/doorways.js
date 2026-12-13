export const DOORWAY = Object.freeze({
    height: 1.65,
    recess: 0.28,
    frameWidth: 0.12,
    lintelHeight: 0.12
});

export function doorwaySurface(hit,angle) {
    const u = hit.textureU;

    const framed =
        u < DOORWAY.frameWidth ||
        u > 1-DOORWAY.frameWidth;

    if (framed) {
        return {
            ...hit,
            frame:true,
            recessed:false
        };
    }

    const normal = hit.side === 0
        ? Math.abs(Math.cos(angle))
        : Math.abs(Math.sin(angle));

    const offset =
        DOORWAY.recess / Math.max(normal,0.001);

    const distance = hit.distance+offset;

    if (distance >= hit.exit) {
        return {
            ...hit,
            frame:true,
            recessed:false
        };
    }

    const lateral = hit.side === 0
        ? Math.sin(angle)
        : Math.cos(angle);

    const reversed =
        (hit.side === 0 && Math.cos(angle)>0) ||
        (hit.side === 1 && Math.sin(angle)<0);

    const shifted =
        u + lateral*offset*(reversed?-1:1);

    if (
        shifted < DOORWAY.frameWidth ||
        shifted > 1-DOORWAY.frameWidth
    ) {
        return {
            ...hit,
            frame:true,
            recessed:false
        };
    }

    return {
        ...hit,
        distance,
        textureU:
            (shifted-DOORWAY.frameWidth) /
            (1-2*DOORWAY.frameWidth),
        frame:false,
        recessed:true
    };
}
