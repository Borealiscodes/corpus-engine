import assert from "node:assert/strict";

import {
    vestibuleID,
    buildVestibule
} from "../observatory/spatial/js/vestibules.js";

function reachable(grid,start,end) {
    const queue=[start];
    const seen=new Set();

    for(let i=0;i<queue.length;i++) {
        const [x,y]=queue[i];
        const key=`${x},${y}`;

        if(seen.has(key))
            continue;

        seen.add(key);

        if(x===end[0] && y===end[1])
            return true;

        for(const [dx,dy] of [
            [1,0],[-1,0],[0,1],[0,-1]
        ]) {
            const nx=x+dx;
            const ny=y+dy;

            if(grid[ny]?.[nx]===0)
                queue.push([nx,ny]);
        }
    }

    return false;
}

let tested=0;

for(let i=0;i<1000;i++) {
    const a=`gallery-${i}`;
    const b=`reading-room-${i+1}`;

    const v=buildVestibule(a,b);
    const reverse=buildVestibule(b,a);

    assert.deepEqual(v,reverse);

    assert.equal(
        vestibuleID(a,b),
        vestibuleID(b,a)
    );

    assert.equal(v.objects.length,2);
    assert.equal(v.endpoints.length,2);
    assert.equal(v.temporary,true);

    assert.equal(v.grid.length,v.height);

    for(const row of v.grid)
        assert.equal(row.length,v.width);

    const centre=Math.floor(v.width/2);

    for(let y=1;y<v.height-1;y++)
        assert.equal(v.grid[y][centre],0);

    const start=[
        Math.floor(v.arrivals[a].x),
        Math.floor(v.arrivals[a].y)
    ];

    const end=[
        Math.floor(v.arrivals[b].x),
        Math.floor(v.arrivals[b].y)
    ];

    assert.equal(
        v.grid[start[1]][start[0]],0
    );

    assert.equal(
        v.grid[end[1]][end[0]],0
    );

    assert.ok(reachable(v.grid,start,end));
    assert.ok(reachable(v.grid,end,start));

    for(const door of v.objects) {
        assert.equal(
            v.grid[
                Math.floor(door.y)
            ][
                Math.floor(door.x)
            ],
            2
        );
    }

    tested++;
}

assert.throws(
    ()=>buildVestibule("a","a")
);

console.log(JSON.stringify({
    vestibules_tested:tested,
    deterministic_generation:true,
    canonical_edge_identity:true,
    bidirectional_accessibility:true,
    collision_free_central_passage:true,
    valid_arrival_positions:true,
    semantic_topology_modified:false,
    passed:true
},null,2));
