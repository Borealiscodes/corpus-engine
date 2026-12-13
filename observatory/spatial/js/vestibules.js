function hash(text) {
    let h=2166136261;

    for(const ch of text) {
        h^=ch.charCodeAt(0);
        h=Math.imul(h,16777619);
    }

    return h>>>0;
}

export function vestibuleID(a,b) {
    if(a===b)
        throw new Error("Self-connected vestibule");

    return "vestibule:"+
        JSON.stringify([a,b].sort());
}

export function buildVestibule(a,b) {
    const endpoints=[a,b].sort();

    const id=vestibuleID(a,b);
    const seed=hash(id);

    const width=7+2*(seed%2);
    const height=9+2*((seed>>>4)%3);

    const centre=Math.floor(width/2);

    const grid=Array.from(
        {length:height},
        (_,y)=>Array.from(
            {length:width},
            (_,x)=>
                x===0 ||
                y===0 ||
                x===width-1 ||
                y===height-1
                    ? 1 : 0
        )
    );

    // Recessed doors at opposite ends.

    grid[0][centre]=2;
    grid[height-1][centre]=2;

    // Architectural columns along the sides.

    for(let y=3;y<height-3;y+=4) {
        grid[y][1]=5;
        grid[y][width-2]=5;
    }

    const objects=[
        {
            type:"door",
            id:endpoints[0],
            x:centre+0.5,
            y:0.5,
            side:"north"
        },
        {
            type:"door",
            id:endpoints[1],
            x:centre+0.5,
            y:height-0.5,
            side:"south"
        }
    ];

    const arrivals={
        [endpoints[0]]:{
            x:centre+0.5,
            y:1.5,
            angle:Math.PI/2
        },

        [endpoints[1]]:{
            x:centre+0.5,
            y:height-1.5,
            angle:-Math.PI/2
        }
    };

    return {
        id,
        kind:"vestibule",
        temporary:true,
        endpoints,
        seed,
        width,
        height,
        grid,
        objects,
        arrivals,

        style:{
            name:"Connecting Vestibule",
            floor:"limestone",
            ceilingMaterial:"limestone",
            ceilingHeight:2.4,
            eyeHeight:0.625,
            tint:"#8a8975",
            illumination:0.85
        }
    };
}
