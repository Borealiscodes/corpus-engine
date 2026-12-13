const SIZE = 128;

function randomGenerator(seed) {
    return () => {
        seed = (
            Math.imul(1664525,seed)+1013904223
        ) >>> 0;

        return seed/4294967296;
    };
}

function makeTexture(kind) {
    const canvas=document.createElement("canvas");

    canvas.width=SIZE;
    canvas.height=SIZE;

    const ctx=canvas.getContext("2d");
    const random=randomGenerator(8192);

    const palettes={
        limestone:["#77796b","#929183","#666b60"],
        marble:["#a4a69a","#858c83","#b1b2a5"],
        parquet:["#735638","#8a6945","#61492f"],
        slate:["#48565a","#59666a","#3d494d"],
        terracotta:["#805b47","#98705a","#6c4d3c"]
    };

    const palette=palettes[kind] || palettes.limestone;

    ctx.fillStyle="#30352e";
    ctx.fillRect(0,0,SIZE,SIZE);

    const tile=kind==="parquet"?16:32;

    for(let y=0;y<SIZE;y+=tile) {
        for(let x=0;x<SIZE;x+=tile) {
            ctx.fillStyle=palette[
                Math.floor(random()*palette.length)
            ];

            ctx.fillRect(x+1,y+1,tile-2,tile-2);

            ctx.fillStyle="#ffffff18";
            ctx.fillRect(x+1,y+1,tile-2,1);

            ctx.fillStyle="#00000030";
            ctx.fillRect(x+1,y+tile-2,tile-2,1);

            if(kind==="parquet") {
                for(let i=0;i<9;i++) {
                    const gx=x+random()*tile;
                    const gy=y+random()*tile;

                    ctx.strokeStyle="#23180d25";
                    ctx.beginPath();
                    ctx.moveTo(gx,gy);
                    ctx.lineTo(
                        gx+(random()-0.5)*2,
                        Math.min(y+tile-2,gy+12)
                    );
                    ctx.stroke();
                }
            }

            if(kind==="marble") {
                ctx.strokeStyle="#e5e8df35";
                ctx.beginPath();
                ctx.moveTo(x,y+random()*tile);
                ctx.bezierCurveTo(
                    x+8,y+8,
                    x+20,y+24,
                    x+tile,y+random()*tile
                );
                ctx.stroke();
            }
        }
    }

    const image=ctx.getImageData(0,0,SIZE,SIZE);

    for(let i=0;i<image.data.length;i+=4) {
        const noise=(random()-0.5)*14;

        image.data[i]+=noise;
        image.data[i+1]+=noise;
        image.data[i+2]+=noise;
    }

    return image.data;
}

export class FloorRenderer {
    constructor() {
        this.textures=new Map();

        // Render at reduced resolution for performance.
        this.canvas=document.createElement("canvas");
        this.ctx=this.canvas.getContext("2d");
        this.image=null;
    }

    texture(kind) {
        if(!this.textures.has(kind))
            this.textures.set(kind,makeTexture(kind));

        return this.textures.get(kind);
    }

    render(
        ctx,player,fov,atmosphere={},
        planeHeight=0.625,
        horizon=ctx.canvas.height/2
    ) {
        const W=ctx.canvas.width;
        const H=ctx.canvas.height;

        const top=Math.max(
            0,Math.min(H,Math.floor(horizon))
        );

        const visibleHeight=H-top;

        if(visibleHeight<=0) return;

        const width=Math.min(480,W);
        const ratio=width/W;

        const height=Math.max(
            1,Math.ceil(visibleHeight*ratio)
        );

        if(
            this.canvas.width!==width ||
            this.canvas.height!==height ||
            !this.image
        ) {
            this.canvas.width=width;
            this.canvas.height=height;

            this.image=this.ctx.createImageData(
                width,height
            );
        }

        const pixels=this.image.data;

        const texture=this.texture(
            atmosphere.floor || "limestone"
        );

        const directionX=Math.cos(player.angle);
        const directionY=Math.sin(player.angle);

        const plane=Math.tan(fov/2);

        const rightX=-directionY*plane;
        const rightY=directionX*plane;

        const focal=W/(2*plane);

        for(let y=0;y<height;y++) {
            const screenY=top+
                (y+0.5)*visibleHeight/height;

            const distance=planeHeight*focal/
                Math.max(0.5,screenY-horizon);

            const stepX=2*distance*rightX/width;
            const stepY=2*distance*rightY/width;

            let wx=player.x+
                distance*(directionX-rightX)+stepX/2;

            let wy=player.y+
                distance*(directionY-rightY)+stepY/2;

            const light=Math.max(
                0.10,
                0.85/(1+distance*0.12)
            );

            for(let x=0;x<width;x++) {
                const tx=Math.floor(wx*32)&127;
                const ty=Math.floor(wy*32)&127;

                const source=(ty*SIZE+tx)*4;
                const dest=(y*width+x)*4;

                pixels[dest]=texture[source]*light;
                pixels[dest+1]=texture[source+1]*light;
                pixels[dest+2]=texture[source+2]*light;
                pixels[dest+3]=255;

                wx+=stepX;
                wy+=stepY;
            }
        }

        this.ctx.putImageData(this.image,0,0);

        ctx.imageSmoothingEnabled=false;

        ctx.drawImage(
            this.canvas,
            0,top,W,visibleHeight
        );
    }
}
