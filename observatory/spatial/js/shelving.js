function reachable(grid,spawn) {
    const x=Math.floor(spawn.x);
    const y=Math.floor(spawn.y);

    const queue=[[x,y]];
    const seen=new Set([`${x},${y}`]);

    for(let i=0;i<queue.length;i++) {
        const [cx,cy]=queue[i];

        for(const [dx,dy] of [
            [1,0],[-1,0],[0,1],[0,-1]
        ]) {
            const nx=cx+dx;
            const ny=cy+dy;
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

function allAccessible(grid,objects,spawn) {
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

export function extendShelving(
    grid,objects,spawn,style
) {
    const h=grid.length;
    const w=grid[0].length;

    const protectedCells=new Set();

    const protect=(x,y)=>
        protectedCells.add(`${x},${y}`);

    // Preserve the immediate approaches to doors.
    for(const object of objects) {
        if(object.type!=="door") continue;

        const x=Math.floor(object.x);
        const y=Math.floor(object.y);

        for(let dy=-2;dy<=2;dy++)
            for(let dx=-2;dx<=2;dx++)
                protect(x+dx,y+dy);
    }

    // Preserve the central circulation aisle.
    for(let y=0;y<h;y++) {
        for(let dx=-1;dx<=1;dx++)
            protect(Math.floor(w/2)+dx,y);
    }

    const vertical=style.shelving%2===0;

    const candidates=objects
        .filter(object=>(object.type==="book" || object.type==="shelf"))
        .map(object=>[
            Math.floor(object.x),
            Math.floor(object.y)
        ]);

    let added=0;

    for(const [x,y] of candidates) {
        const offsets=vertical
            ? [[0,1],[0,-1]]
            : [[1,0],[-1,0]];

        for(const [dx,dy] of offsets) {
            const nx=x+dx;
            const ny=y+dy;

            if(grid[ny]?.[nx]!==0)
                continue;

            if(protectedCells.has(`${nx},${ny}`))
                continue;

            grid[ny][nx]=3;

            if(allAccessible(grid,objects,spawn)) {
                added++;
            } else {
                grid[ny][nx]=0;
            }
        }
    }

    return added;
}
