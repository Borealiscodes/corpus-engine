const $ = id => document.getElementById(id);
const canvas = $("screen");
const ctx = canvas.getContext("2d");

const base = "../shared/";

const [world, index] = await Promise.all([
    fetch(base+"world-v2.json").then(r=>r.json()),
    fetch(base+"index.json").then(r=>r.json())
]);

const manuscripts = new Map(index.map(r=>[r.id,r]));
const rooms = world.rooms;
const cache = new Map();

const keys = new Set();
const player = {x:2.5,y:2.5,angle:0};
const history = [];

let room;
let grid;
let objects;
let size;
let target = null;
let generation = 0;

const FOV = Math.PI/3;

function resize() {
    canvas.width = Math.min(960,window.innerWidth);
    canvas.height = Math.round(
        canvas.width*window.innerHeight/window.innerWidth
    );
}

resize();
window.addEventListener("resize",resize);

function enterRoom(id, remember=true) {
    if (!rooms[id]) return;

    if (room && remember) history.push(room.id);

    room = rooms[id];

    const entries = room.doors.map(id=>({
        type:"door",
        id,
        label:rooms[id].title
    }));

    if (room.parent) entries.push({
        type:"door",
        id:room.parent,
        label:"Return: "+rooms[room.parent].title
    });

    for (const id of room.manuscripts) {
        entries.push({
            type:"book",
            id,
            label:manuscripts.get(id)?.title || id
        });
    }

    size = Math.max(
        10,
        Math.ceil(entries.length/4)*2+6
    );

    grid = Array.from({length:size},(_,y)=>
        Array.from({length:size},(_,x)=>
            x===0 || y===0 ||
            x===size-1 || y===size-1 ? 1:0
        )
    );

    objects = [];

    // Distribute objects along the four interior walls.
    entries.forEach((entry,i)=>{
        const side = i%4;
        const slot = Math.floor(i/4);
        const p = 2+slot*2;

        let x,y;

        if (side===0) {x=size-2;y=p;}
        if (side===1) {x=p;y=size-2;}
        if (side===2) {x=1;y=p;}
        if (side===3) {x=p;y=1;}

        grid[y][x] = entry.type==="door" ? 2:3;

        objects.push({
            ...entry,
            x:x+0.5,
            y:y+0.5
        });
    });

    player.x = size/2;
    player.y = size/2;
    player.angle = 0;

    $("room").textContent = room.title;
    $("status").textContent =
        `${room.manuscripts.length} manuscripts · `+
        `${room.doors.length} onward connections`;

    target = null;
}

function wall(x,y) {
    return grid[Math.floor(y)]?.[Math.floor(x)] ?? 1;
}

function move(dx,dy) {
    const radius = 0.2;

    function clear(x,y) {
        return !wall(x-radius,y-radius)
            && !wall(x+radius,y-radius)
            && !wall(x-radius,y+radius)
            && !wall(x+radius,y+radius);
    }

    if (clear(player.x+dx,player.y))
        player.x += dx;

    if (clear(player.x,player.y+dy))
        player.y += dy;
}

function cast(angle) {
    const dx = Math.cos(angle);
    const dy = Math.sin(angle);

    let mx = Math.floor(player.x);
    let my = Math.floor(player.y);

    const deltaX = Math.abs(1/(dx || 1e-10));
    const deltaY = Math.abs(1/(dy || 1e-10));

    const sx = dx<0 ? -1:1;
    const sy = dy<0 ? -1:1;

    let sideX = (
        dx<0 ? player.x-mx : mx+1-player.x
    )*deltaX;

    let sideY = (
        dy<0 ? player.y-my : my+1-player.y
    )*deltaY;

    let distance = 0;
    let side = 0;
    let cell = 0;

    for (let i=0;i<256;i++) {
        if (sideX<sideY) {
            distance=sideX;
            sideX+=deltaX;
            mx+=sx;
            side=0;
        } else {
            distance=sideY;
            sideY+=deltaY;
            my+=sy;
            side=1;
        }

        cell=grid[my]?.[mx] ?? 1;

        if (cell) break;
    }

    return {distance,side,cell};
}

function angleDifference(a,b) {
    return Math.atan2(
        Math.sin(a-b),
        Math.cos(a-b)
    );
}

function render() {
    const W=canvas.width;
    const H=canvas.height;

    ctx.fillStyle="#111a15";
    ctx.fillRect(0,0,W,H/2);

    ctx.fillStyle="#171914";
    ctx.fillRect(0,H/2,W,H/2);

    const depth = new Float32Array(W);

    for (let x=0;x<W;x++) {
        const offset = (x/W-0.5)*FOV;
        const hit = cast(player.angle+offset);

        const d=Math.max(
            0.01,
            hit.distance*Math.cos(offset)
        );

        depth[x]=d;

        const h=Math.min(H*3,H/d);
        const shade=Math.max(
            0.18,
            1/(1+d*0.16)
        )*(hit.side ? 0.72:1);

        const colour =
            hit.cell===2 ? [90,155,125]:
            hit.cell===3 ? [145,120,76]:
                           [83,103,89];

        ctx.fillStyle=`rgb(${
            colour.map(c=>Math.floor(c*shade)).join(",")
        })`;

        ctx.fillRect(x,(H-h)/2,1,h);
    }

    target=null;
    let best=Infinity;

    ctx.textAlign="center";
    ctx.font="12px monospace";

    for (const obj of objects) {
        const dx=obj.x-player.x;
        const dy=obj.y-player.y;
        const distance=Math.hypot(dx,dy);

        const angle=angleDifference(
            Math.atan2(dy,dx),
            player.angle
        );

        if (Math.abs(angle)>FOV/2) continue;

        const x=Math.round(W*(0.5+angle/FOV));
        const corrected=distance*Math.cos(angle);

        if (corrected>depth[x]+0.85) continue;

        const label=obj.label.length>55
            ? obj.label.slice(0,52)+"..."
            : obj.label;

        const y=Math.max(
            24,
            H/2-H/(corrected+0.1)*0.35
        );

        const width=ctx.measureText(label).width+12;

        ctx.fillStyle="#080c09dd";
        ctx.fillRect(x-width/2,y-14,width,20);

        ctx.fillStyle=obj.type==="door"
            ? "#a7d9b7":"#e1c795";

        ctx.fillText(label,x,y);

        if (distance<2.5 &&
            Math.abs(angle)<0.35 &&
            distance<best) {
            best=distance;
            target=obj;
        }
    }

    $("hint").textContent=target
        ? "Enter — "+target.label
        : "WASD / arrows: move and turn · Enter: inspect · Backspace: return";
}

async function inspect(obj) {
    if (!obj) return;

    if (obj.type==="door") {
        enterRoom(obj.id);
        return;
    }

    const entry=manuscripts.get(obj.id);
    if (!entry) return;

    const request=++generation;

    if (document.pointerLockElement)
        document.exitPointerLock();

    keys.clear();

    $("title").textContent=entry.title;
    $("content").textContent="Loading manuscript…";
    $("directory").replaceChildren();

    if (!$("reader").open)
        $("reader").showModal();

    try {
        if (!cache.has(entry.record_file)) {
            cache.set(
                entry.record_file,
                fetch(base+entry.record_file)
                    .then(r=>{
                        if (!r.ok)
                            throw new Error("Record unavailable");
                        return r.json();
                    })
                    .catch(e=>{
                        cache.delete(entry.record_file);
                        throw e;
                    })
            );
        }

        const batch=await cache.get(entry.record_file);
        const record=batch.find(r=>r.id===entry.id);

        if (request!==generation) return;

        $("content").textContent=[
            record.date,
            record.summary || record.passage,
            ...(record.research_questions || []),
            ...(record.central_claims || [])
        ].filter(Boolean).join("\n\n");

        if (/^https?:\/\//i.test(record.publication_url || "")) {
            const link=document.createElement("a");
            link.href=record.publication_url;
            link.textContent="Read publication";
            $("directory").append(link);
        }
    } catch(error) {
        if (request===generation)
            $("content").textContent=error.message;
    }
}

function back() {
    if (history.length)
        enterRoom(history.pop(),false);
    else if (room.parent)
        enterRoom(room.parent,false);
}

window.addEventListener("keydown",e=>{
    if ($("reader").open) return;

    const key=e.key.toLowerCase();

    if ([
        "arrowup","arrowdown",
        "arrowleft","arrowright",
        "backspace","enter"," "
    ].includes(key)) e.preventDefault();

    keys.add(key);

    if (!e.repeat && key==="enter")
        inspect(target);

    if (!e.repeat && key==="backspace")
        back();
});

window.addEventListener("keyup",e=>
    keys.delete(e.key.toLowerCase())
);

window.addEventListener("blur",()=>keys.clear());

canvas.addEventListener("click",()=>{
    if (!document.pointerLockElement)
        canvas.requestPointerLock?.();
});

document.addEventListener("mousemove",e=>{
    if (document.pointerLockElement===canvas)
        player.angle+=e.movementX*0.0025;
});

$("close").onclick=()=>$("reader").close();

$("reader").addEventListener("close",()=>{
    generation++;
    keys.clear();
});

$("home").onclick=()=>{
    history.length=0;
    enterRoom(world.entrance,false);
};

$("full").onclick=()=>{
    if (document.fullscreenElement)
        document.exitFullscreen();
    else
        document.documentElement.requestFullscreen?.();
};

$("list").onclick=()=>{
    generation++;

    if (document.pointerLockElement)
        document.exitPointerLock();

    keys.clear();

    $("title").textContent=room.title;
    $("content").textContent="";
    $("directory").replaceChildren();

    for (const obj of objects) {
        const button=document.createElement("button");

        button.textContent=
            (obj.type==="door" ? "Door: ":"Book: ")+obj.label;

        button.onclick=()=>{
            if (obj.type==="door") {
                $("reader").close();
                enterRoom(obj.id);
            } else {
                inspect(obj);
            }
        };

        $("directory").append(button);
    }

    $("reader").showModal();
};

let last=performance.now();

function loop(now) {
    const dt=Math.min((now-last)/1000,0.05);
    last=now;

    if (!$("reader").open) {
        const speed=3*dt;
        const turn=1.8*dt;

        if (keys.has("a") || keys.has("arrowleft"))
            player.angle-=turn;

        if (keys.has("d") || keys.has("arrowright"))
            player.angle+=turn;

        let forward=0;

        if (keys.has("w") || keys.has("arrowup"))
            forward+=speed;

        if (keys.has("s") || keys.has("arrowdown"))
            forward-=speed;

        move(
            Math.cos(player.angle)*forward,
            Math.sin(player.angle)*forward
        );
    }

    render();
    requestAnimationFrame(loop);
}

enterRoom(world.entrance,false);
requestAnimationFrame(loop);
