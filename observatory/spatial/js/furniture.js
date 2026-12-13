function reachable(grid,spawn) {
    const start=[
        Math.floor(spawn.x),
        Math.floor(spawn.y)
    ];

    const queue=[start];
    const seen=new Set([start.join(",")]);

    for(let i=0;i<queue.length;i++) {
        const [x,y]=queue[i];

        for(const [dx,dy] of [
            [1,0],[-1,0],[0,1],[0,-1]
        ]) {
            const nx=x+dx;
            const ny=y+dy;
            const key=`${nx},${ny}`;

            if(grid[ny]?.[nx]!==0)
                continue;

            if(seen.has(key))
                continue;

            seen.add(key);
            queue.push([nx,ny]);
        }
    }

    return seen;
}

function accessible(grid,objects,spawn) {
    const seen=reachable(grid,spawn);

    return objects.every(object=>{
        const x=Math.floor(object.x);
        const y=Math.floor(object.y);

        return [
            [x+1,y],[x-1,y],
            [x,y+1],[x,y-1]
        ].some(([nx,ny])=>
            seen.has(`${nx},${ny}`)
        );
    });
}

export function furnish(
    grid,objects,spawn,kind,style
) {
    const h=grid.length;
    const w=grid[0].length;

    const protectedCells=new Set();

    for(const object of objects) {
        const x=Math.floor(object.x);
        const y=Math.floor(object.y);

        for(let dy=-2;dy<=2;dy++)
            for(let dx=-2;dx<=2;dx++)
                protectedCells.add(
                    `${x+dx},${y+dy}`
                );
    }

    const candidates=[];

    if(kind==="atrium") {
        candidates.push(
            [5,Math.floor(h/2),3,1],
            [w-8,Math.floor(h/2),3,1],
            [Math.floor(w/2)-1,4,3,1],
            [Math.floor(w/2)-1,h-5,3,1]
        );
    } else if(kind==="reading") {
        candidates.push(
            [4,4,2,1],
            [w-6,h-5,2,1]
        );
    } else {
        const y=style.ornament%2===0
            ? 3 : h-4;

        candidates.push(
            [4,y,3,1],
            [w-7,y,3,1]
        );
    }

    for(const [x,y,width,height] of candidates) {
        const cells=[];

        for(let dy=0;dy<height;dy++)
            for(let dx=0;dx<width;dx++)
                cells.push([x+dx,y+dy]);

        const valid=cells.every(([px,py])=>
            grid[py]?.[px]===0 &&
            !protectedCells.has(`${px},${py}`) &&
            Math.hypot(
                px+0.5-spawn.x,
                py+0.5-spawn.y
            )>2
        );

        if(!valid) continue;

        for(const [px,py] of cells)
            grid[py][px]=4;

        if(!accessible(grid,objects,spawn)) {
            for(const [px,py] of cells)
                grid[py][px]=0;
        }
    }
}
