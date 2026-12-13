export function overscanDimensions(
    width,height,maxRoll
) {
    const limit=Math.min(
        Math.PI/2,
        Math.abs(maxRoll)
    );

    const widthAngle=Math.min(
        limit,
        Math.atan2(height,width)
    );

    const heightAngle=Math.min(
        limit,
        Math.atan2(width,height)
    );

    const requiredWidth=
        width*Math.cos(widthAngle) +
        height*Math.sin(widthAngle);

    const requiredHeight=
        height*Math.cos(heightAngle) +
        width*Math.sin(heightAngle);

    // Preserve integer alignment around
    // the original viewport centre.

    const W=width+2*Math.ceil(
        (requiredWidth-width)/2
    )+4;

    const H=height+2*Math.ceil(
        (requiredHeight-height)/2
    )+4;

    return {
        width:W,
        height:H,
        viewportWidth:width,
        viewportHeight:height,
        offsetX:(W-width)/2,
        offsetY:(H-height)/2
    };
}

export function focalLength(width,fov) {
    return width/(2*Math.tan(fov/2));
}

export function expandedFOV(
    renderWidth,focal
) {
    return 2*Math.atan(
        renderWidth/(2*focal)
    );
}
