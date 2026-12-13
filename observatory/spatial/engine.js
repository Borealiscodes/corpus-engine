import {renderAutomap} from "./js/automap.js";
import {Raycaster} from "./js/raycaster.js";

const $ = id => document.getElementById(id);
const canvas = $("screen");
const ctx = canvas.getContext("2d");
const renderer = new Raycaster(canvas);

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
let mapMode = false;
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


function render() {
    const W = canvas.width;
    const H = canvas.height;

    const depth = renderer.render(grid, player);

    target = null;
    let best = Infinity;

    ctx.textAlign = "center";
    ctx.font = "12px monospace";

    const visible = [];

    for (const obj of objects) {
        const projection = renderer.project(player, obj);

        if (!projection) continue;

        const column = Math.floor(projection.x);

        if (
            projection.depth >
            depth[column] + 0.85
        ) continue;

        visible.push({obj, projection});

        if (
            projection.distance < 2.5 &&
            Math.abs(projection.angle) < 0.35 &&
            projection.distance < best
        ) {
            best = projection.distance;
            target = obj;
        }
    }

    // Draw distant labels before nearer labels.
    visible.sort(
        (a,b) => b.projection.depth-a.projection.depth
    );

    for (const {obj, projection:p} of visible) {
        const label = obj.label.length > 55
            ? obj.label.slice(0,52)+"..."
            : obj.label;

        const y = Math.max(
            24,
            H/2-p.scale*0.65-8
        );

        const width = ctx.measureText(label).width+12;

        ctx.fillStyle = "#080c09e8";
        ctx.fillRect(p.x-width/2,y-14,width,20);

        ctx.strokeStyle = obj === target
            ? "#e5d7a3"
            : "#62796a";

        ctx.strokeRect(p.x-width/2,y-14,width,20);

        ctx.fillStyle = obj.type === "door"
            ? "#b7d9c2"
            : "#e1c795";

        ctx.fillText(label,p.x,y);
    }

    $("hint").textContent = target
        ? "Enter — "+target.label
        : "WASD / arrows · Q/E strafe · Enter inspect · M map";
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

    if (!e.repeat && key === "m") {
        mapMode = !mapMode;

        if (document.pointerLockElement)
            document.exitPointerLock();
    }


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
        const speed=(keys.has("shift") ? 5 : 3)*dt;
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

        let lateral=0;

        if (keys.has("q")) lateral-=speed;
        if (keys.has("e")) lateral+=speed;

        if (forward && lateral) {
            forward *= Math.SQRT1_2;
            lateral *= Math.SQRT1_2;
        }

        move(
            Math.cos(player.angle)*forward
                - Math.sin(player.angle)*lateral,

            Math.sin(player.angle)*forward
                + Math.cos(player.angle)*lateral
        );
    }

    render();

    if (mapMode) {
        renderAutomap(
            ctx,grid,player,objects,target
        );

        $("hint").textContent =
            "Automap · M first-person · Directory lists objects";
    }

    requestAnimationFrame(loop);
}

enterRoom(world.entrance,false);
requestAnimationFrame(loop);
