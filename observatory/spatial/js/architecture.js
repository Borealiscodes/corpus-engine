import {verticalGeometry} from "./geometry.js";
import {composeShelves} from "./collections.js";
import {furnish} from "./furniture.js";
import {extendShelving} from "./shelving.js";
import {architecturalIdentity} from "./identity.js";
function hash(text) {
    let h = 2166136261;

    for (const char of text) {
        h ^= char.charCodeAt(0);
        h = Math.imul(h,16777619);
    }

    return h >>> 0;
}

function createGrid(w,h) {
    return Array.from({length:h},(_,y) =>
        Array.from({length:w},(_,x) =>
            x===0 || y===0 || x===w-1 || y===h-1
                ? 1 : 0
        )
    );
}

function put(grid,x,y,material) {
    if (grid[y] && x>=0 && x<grid[y].length)
        grid[y][x]=material;
}

function rectangle(grid,x,y,w,h,material) {
    for (let dy=0;dy<h;dy++)
        for (let dx=0;dx<w;dx++)
            put(grid,x+dx,y+dy,material);
}

function classify(room) {
    if (room.id==="entrance")
        return "atrium";

    if (room.kind==="distribution_hall")
        return "concourse";

    if (/chronolog|20[0-9]{2}/i.test(
        room.id+" "+room.title
    ))
        return "chronological";

    if (/programme|program-/i.test(room.id))
        return "programme";

    if (/disciplin|domain/i.test(room.id))
        return "disciplinary";

    if (/concept/i.test(room.id))
        return "conceptual";

    if (room.manuscripts.length<=4 &&
        room.manuscripts.length>0)
        return "reading";

    return "gallery";
}

const STYLES = {
    atrium: {
        width:34,height:28,
        name:"Grand Atrium",
        tint:"#80937b"
    },
    concourse: {
        width:30,height:20,
        name:"Distribution Concourse",
        tint:"#8c8063"
    },
    chronological: {
        width:22,height:30,
        name:"Historical Gallery",
        tint:"#93866e"
    },
    programme: {
        width:30,height:22,
        name:"Research Wing",
        tint:"#657f91"
    },
    disciplinary: {
        width:26,height:24,
        name:"Disciplinary Library",
        tint:"#83715e"
    },
    conceptual: {
        width:22,height:22,
        name:"Conceptual Gallery",
        tint:"#77718b"
    },
    reading: {
        width:18,height:16,
        name:"Reading Room",
        tint:"#a18a68"
    },
    gallery: {
        width:24,height:20,
        name:"Manuscript Gallery",
        tint:"#708575"
    }
};

function wallSlots(w,h) {
    const sides = [[],[],[],[]];

    for (let x=3;x<w-3;x+=4) {
        sides[0].push({
            x,y:0,
            side:"north",
            dx:0,dy:1
        });

        sides[1].push({
            x,y:h-1,
            side:"south",
            dx:0,dy:-1
        });
    }

    for (let y=3;y<h-3;y+=4) {
        sides[2].push({
            x:0,y,
            side:"west",
            dx:1,dy:0
        });

        sides[3].push({
            x:w-1,y,
            side:"east",
            dx:-1,dy:0
        });
    }

    // Distribute entrances across all four walls.
    const result=[];

    for (
        let i=0;
        i<Math.max(...sides.map(s=>s.length));
        i++
    ) {
        for (const side of sides)
            if (side[i]) result.push(side[i]);
    }

    return result;
}

function shelfSlots(w,h,kind) {
    const result=[];

    const add=(x,y)=>result.push({x,y});

    if (kind==="chronological") {
        for (let x=4;x<w-4;x+=5)
            for (let y=4;y<h-4;y+=3)
                add(x,y);
    } else if (kind==="concourse") {
        for (let x=4;x<w-4;x+=3) {
            add(x,4);
            add(x,h-5);
        }
    } else {
        for (let y=4;y<h-4;y+=4)
            for (let x=4;x<w-4;x+=4)
                add(x,y);
    }

    // Keep the central walking aisle clear.
    return result.filter(slot =>
        Math.abs(slot.x-w/2)>2
    );
}

function ornament(grid,w,h,kind,seed) {
    if (kind==="atrium") {
        for (const x of [6,w-8])
            for (const y of [6,h-8])
                rectangle(grid,x,y,2,2,5);
    }

    if (kind==="programme" ||
        kind==="disciplinary") {
        for (let y=5;y<h-5;y+=6) {
            put(grid,3,y,5);
            put(grid,w-4,y,5);
        }
    }

    if (kind==="conceptual") {
        const offset=seed%3;

        put(grid,5,5+offset,5);
        put(grid,w-6,h-6-offset,5);
    }
}

export function buildArchitecture(
    room,
    rooms,
    manuscripts
) {
    const kind=classify(room);
    const style={
        ...STYLES[kind],
        ...architecturalIdentity(room,kind),
        ...verticalGeometry(kind)
    };
    const seed=hash(room.id);

    const destinations=[...new Set([
        ...room.doors,
        ...(room.parent?[room.parent]:[])
    ])];

    const collections=composeShelves(
        room,manuscripts,6
    );

    let w=style.width;
    let h=style.height;

    if (kind!=="atrium") {
        w+=2*(seed%3);
        h+=2*((seed>>>4)%3);
    }

    let grid;
    let shelves;

    while (true) {
        grid=createGrid(w,h);
        ornament(grid,w,h,kind,seed);

        shelves=shelfSlots(w,h,kind)
            .filter(({x,y})=>grid[y][x]===0);

        if (
            wallSlots(w,h).length>=destinations.length &&
            shelves.length>=collections.length
        ) break;

        w+=4;
        h+=4;
    }

    const objects=[];
    const doors=wallSlots(w,h);

    // Doors are embedded in the perimeter.
    destinations.forEach((id,i)=>{
        const slot=doors[i];

        put(grid,slot.x,slot.y,2);

        // Clear the interior approach.
        put(
            grid,
            slot.x+slot.dx,
            slot.y+slot.dy,
            0
        );

        put(
            grid,
            slot.x+2*slot.dx,
            slot.y+2*slot.dy,
            0
        );

        objects.push({
            type:"door",
            id,
            label:
                (id===room.parent?"Return: ":"")+
                rooms[id].title,
            x:slot.x+0.5,
            y:slot.y+0.5,
            side:slot.side,
            destination:{
                title:rooms[id].title,
                kind:classify(rooms[id]),
                manuscripts:(
                    rooms[id].display_manuscripts ||
                    rooms[id].manuscripts ||
                    []
                ).length,
                connections:rooms[id].doors.length
            }
        });
    });

    // Prefer books near the initial viewpoint.
    const cx=Math.floor(w/2)+0.5;
    const cy=Math.floor(h/2)+0.5;

    shelves.sort((a,b)=>
        Math.hypot(a.x-cx,a.y-cy)-
        Math.hypot(b.x-cx,b.y-cy)
    );

    collections.forEach((collection,i)=>{
        const slot=shelves[i];

        put(grid,slot.x,slot.y,3);

        objects.push({
            ...collection,
            x:slot.x+0.5,
            y:slot.y+0.5
        });
    });

    // Decorative shelving along the perimeter.
    for (let x=2;x<w-2;x++) {
        if (
            grid[0][x]===1 &&
            grid[0][x-1]!==2 &&
            grid[0][x+1]!==2
        )
            grid[0][x]=3;

        if (
            grid[h-1][x]===1 &&
            grid[h-1][x-1]!==2 &&
            grid[h-1][x+1]!==2
        )
            grid[h-1][x]=3;
    }

    const spawn={
        x:cx,
        y:cy,
        angle:0
    };

    put(grid,Math.floor(cx),Math.floor(cy),0);

    // Initially face the nearest readable bookshelf.
    const nearest=objects
        .filter(object=>object.type==="shelf")
        .sort((a,b)=>
            Math.hypot(a.x-cx,a.y-cy)-
            Math.hypot(b.x-cx,b.y-cy)
        )[0];

    if (nearest) {
        spawn.angle=Math.atan2(
            nearest.y-cy,
            nearest.x-cx
        );
    }

    extendShelving(
        grid,objects,spawn,style
    );

    furnish(
        grid,objects,spawn,kind,style
    );

    return {
        kind,
        style,
        grid,
        objects,
        spawn,
        width:w,
        height:h
    };
}
