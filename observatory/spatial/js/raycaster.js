import {DOORWAY, doorwaySurface} from "./doorways.js";
import {FloorRenderer} from "./floors.js";
import {createTextures} from "./textures.js";
import {traceRay} from "./trace.js";
import {EYE_HEIGHT} from "./geometry.js";

export const FOV = Math.PI/3;

// Retain the previous single-hit interface.
export function castRay(grid,player,angle) {
    const hits = traceRay(
        grid,player,angle,
        {ceilingHeight:2.65}
    );

    const hit = hits[0];

    return hit
        ? {...hit,cell:hit.material}
        : null;
}

export class Raycaster {
    constructor(canvas) {
        this.canvas = canvas;
        this.ctx = canvas.getContext("2d");

        this.textures = createTextures();

        this.floor = new FloorRenderer();
        this.ceiling = new FloorRenderer();

        this.depth = new Float32Array(
            canvas.width
        );

        this.geometry = {
            eyeHeight:EYE_HEIGHT,
            ceilingHeight:2.65
        };
    }

    get focalLength() {
        const width=
            this.viewportWidth ||
            this.canvas.width;

        return width/(2*Math.tan(FOV/2));
    }

    get renderFOV() {
        return 2*Math.atan(
            this.canvas.width/
            (2*this.focalLength)
        );
    }

    drawPlanes(player,atmosphere) {
        const ctx = this.ctx;
        const W = this.canvas.width;
        const H = this.canvas.height;

        const geometry = this.geometry;

        this.floor.render(
            ctx,
            player,
            this.renderFOV,
            atmosphere,
            geometry.eyeHeight,
            this.horizon
        );

        ctx.save();

        ctx.translate(0,H);
        ctx.scale(1,-1);

        this.ceiling.render(
            ctx,
            player,
            this.renderFOV,
            {
                floor:
                    atmosphere.ceilingMaterial ||
                    "limestone"
            },
            geometry.ceilingHeight -
                geometry.eyeHeight,
            H-this.horizon
        );

        ctx.restore();

        ctx.fillStyle = "rgba(0,0,0,0.35)";

        ctx.fillRect(
            0,0,W,
            Math.max(0,Math.min(H,this.horizon))
        );
    }

    projectHeight(height,distance,focal) {
        return this.horizon -
            focal*(
                height-this.geometry.eyeHeight
            )/distance;
    }

    drawTop(x,hit,near,far,focal,light) {
        const ctx = this.ctx;

        if (
            hit.height >=
            this.geometry.eyeHeight
        ) return;

        const a = this.projectHeight(
            hit.height,near,focal
        );

        const b = this.projectHeight(
            hit.height,far,focal
        );

        const top = Math.min(a,b);
        const height = Math.abs(a-b);

        if (height < 0.1) return;

        // Timber furniture has a lighter upper surface.
        ctx.fillStyle = hit.material === 4
            ? "#9b805a"
            : "#81745c";

        ctx.fillRect(
            x,top,1,height+0.5
        );

        ctx.fillStyle =
            `rgba(0,0,0,${1-light})`;

        ctx.fillRect(
            x,top,1,height+0.5
        );
    }

    drawFace(x,hit,distance,focal,light) {
        const ctx = this.ctx;

        const top = this.projectHeight(
            hit.height,distance,focal
        );

        const bottom = this.projectHeight(
            0,distance,focal
        );

        const height = bottom-top;

        const texture =
            this.textures.get(hit.material) ||
            this.textures.get(1);

        const tx = Math.max(
            0,
            Math.min(
                texture.width-1,
                Math.floor(
                    hit.textureU*texture.width
                )
            )
        );

        if (hit.material === 2) {
            const masonry=this.textures.get(1);

            const mx=Math.max(
                0,
                Math.min(
                    masonry.width-1,
                    Math.floor(
                        hit.textureU*masonry.width
                    )
                )
            );

            // Draw the architectural surround.
            ctx.drawImage(
                masonry,
                mx,0,1,masonry.height,
                x,top,1,height
            );

            const surface=doorwaySurface(
                hit,
                hit.rayAngle
            );

            const correction=hit.correction;

            const doorDistance=Math.max(
                0.01,
                surface.distance*correction
            );

            const openingTop=this.projectHeight(
                DOORWAY.height,
                distance,
                focal
            );

            const doorTop=this.projectHeight(
                DOORWAY.height,
                doorDistance,
                focal
            );

            const doorBottom=this.projectHeight(
                0,
                doorDistance,
                focal
            );

            if (!surface.frame) {
                const doorX=Math.max(
                    0,
                    Math.min(
                        texture.width-1,
                        Math.floor(
                            surface.textureU *
                            texture.width
                        )
                    )
                );

                // Dark interior of the doorway recess.
                ctx.fillStyle="#171b16";

                ctx.fillRect(
                    x,openingTop,1,
                    bottom-openingTop
                );

                ctx.drawImage(
                    texture,
                    doorX,0,1,texture.height,
                    x,doorTop,1,
                    doorBottom-doorTop
                );

                ctx.fillStyle="rgba(0,0,0,0.20)";

                ctx.fillRect(
                    x,doorTop,1,
                    doorBottom-doorTop
                );
            } else {
                // Stone or timber jamb.
                ctx.fillStyle="#716c57";

                ctx.fillRect(
                    x,openingTop,1,
                    bottom-openingTop
                );
            }

            const lintelTop=this.projectHeight(
                DOORWAY.height+
                DOORWAY.lintelHeight,
                distance,
                focal
            );

            ctx.fillStyle="#938b70";

            ctx.fillRect(
                x,lintelTop,1,
                openingTop-lintelTop
            );

        } else {
            ctx.drawImage(
                texture,
                tx,0,1,texture.height,
                x,top,1,height
            );
        }

        if (
            hit.material === 1 ||
            hit.material === 2 ||
            hit.material === 5
        ) {
            const bands = [
                [0.08,0.13,"#665e4c"],
                [hit.height-0.18,
                 hit.height-0.12,"#827d69"],
                [hit.height-0.08,
                 hit.height,"#454a40"]
            ];

            for (const [low,high,colour] of bands) {
                const a = this.projectHeight(
                    high,distance,focal
                );

                const b = this.projectHeight(
                    low,distance,focal
                );

                ctx.fillStyle = colour;

                ctx.fillRect(
                    x,a,1,Math.max(0,b-a)
                );
            }
        }

        ctx.fillStyle =
            `rgba(0,0,0,${1-light})`;

        ctx.fillRect(
            x,top,1,height
        );
    }

    render(grid,player,atmosphere=null) {
        const ctx = this.ctx;

        const W = this.canvas.width;
        const H = this.canvas.height;

        atmosphere = atmosphere || {};

        this.geometry = {
            eyeHeight:
                player.eyeHeight ??
                atmosphere.eyeHeight ??
                EYE_HEIGHT,

            ceilingHeight:
                atmosphere.ceilingHeight || 2.65
        };

        if (this.depth.length !== W)
            this.depth = new Float32Array(W);

        this.depth.fill(Infinity);

        const cameraFocal =
            this.focalLength;

        this.horizon =
            H/2 +
            Math.tan(player.pitch || 0)*
            cameraFocal;

        ctx.imageSmoothingEnabled = false;

        ctx.fillStyle = "#171c17";
        ctx.fillRect(0,0,W,H);

        this.drawPlanes(player,atmosphere);

        const focal = this.focalLength;

        for (let x=0; x<W; x++) {
            const offset = Math.atan(
                (x+0.5-W/2)/focal
            );

            const correction = Math.cos(offset);

            const hits = traceRay(
                grid,
                player,
                player.angle+offset,
                this.geometry
            );

            // Eye-level depth for existing interaction
            // and projected signage.
            for (const hit of hits) {
                if (
                    hit.height >=
                    this.geometry.eyeHeight
                ) {
                    this.depth[x] =
                        hit.distance*correction;

                    break;
                }
            }

            // Painter's algorithm: distant surfaces first.
            for (let i=hits.length-1; i>=0; i--) {
                const hit = {
                    ...hits[i],
                    rayAngle:player.angle+offset,
                    correction
                };

                const near = Math.max(
                    0.01,
                    hit.distance*correction
                );

                const far = Math.max(
                    near,
                    hit.exit*correction
                );

                const light = Math.min(
                    1,
                    Math.max(
                        0.18,
                        1/(1+near*0.10)
                    ) *
                    (hit.side ? 0.82 : 1) *
                    (atmosphere.illumination || 1)
                );

                this.drawTop(
                    x,hit,near,far,focal,light
                );

                this.drawFace(
                    x,hit,near,focal,light
                );
            }
        }

        if (atmosphere.tint) {
            ctx.save();

            ctx.globalCompositeOperation =
                "soft-light";

            ctx.globalAlpha = 0.24;
            ctx.fillStyle = atmosphere.tint;

            ctx.fillRect(0,0,W,H);

            ctx.restore();
        }

        return this.depth;
    }

    project(player,object) {
        const dx = object.x-player.x;
        const dy = object.y-player.y;

        const forward =
            dx*Math.cos(player.angle) +
            dy*Math.sin(player.angle);

        const lateral =
            -dx*Math.sin(player.angle) +
             dy*Math.cos(player.angle);

        if (forward <= 0) return null;

        const focal = this.focalLength;

        const x = this.canvas.width/2 +
            lateral*focal/forward;

        if (x < 0 || x >= this.canvas.width)
            return null;

        return {
            x,
            depth:forward,
            distance:Math.hypot(dx,dy),
            scale:focal/forward,
            angle:Math.atan2(lateral,forward)
        };
    }
}
