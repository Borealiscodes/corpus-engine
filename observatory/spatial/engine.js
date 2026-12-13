import {buildVestibule} from "./js/vestibules.js";
import {overscanDimensions} from "./js/overscan.js";
import {cycleCameraProfile, cameraProfile, stopCamera} from "./js/camera.js";
import {initialiseCamera, resetCamera, updateCamera, CAMERA, clamp} from "./js/camera.js";
import {objectHeight} from "./js/geometry.js";
import {browseShelf} from "./js/shelf-reader.js";
import {Discovery} from "./js/discovery.js";
import {ArchiveSession} from "./js/session.js";
import {doorwayArrival} from "./js/arrival.js";
let atmosphere = null;
import {ArchiveTerminal} from "./js/terminal.js";
import {buildArchitecture} from "./js/architecture.js";
import {renderAutomap} from "./js/automap.js";
import {Raycaster} from "./js/raycaster.js";

const $ = id => document.getElementById(id);
const canvas = $("screen");
const ctx = canvas.getContext("2d");
const renderer = new Raycaster(canvas);

const base = "../shared/";

const [world, index] = await Promise.all([
    fetch(base+"world-v3.json").then(r=>r.json()),
    fetch(base+"index.json").then(r=>r.json())
]);

const manuscripts = new Map(index.map(r=>[r.id,r]));
const rooms = world.rooms;
const cache = new Map();

const keys = new Set();
const player = {x:2.5,y:2.5,angle:0};
initialiseCamera(player);
const history = [];

let room;
let grid;
let objects;
let size;
let target = null;
let mapMode = false;
let generation = 0;
let vestibule = null;

const FOV = Math.PI/3;

let viewportWidth=0;
let viewportHeight=0;

function resize() {
    viewportWidth=Math.max(
        1,Math.min(960,window.innerWidth)
    );

    viewportHeight=Math.max(
        1,Math.round(
            viewportWidth*
            window.innerHeight/
            window.innerWidth
        )
    );

    configureRenderSurface();
}

function configureRenderSurface() {
    const dimensions=mapMode
        ? {
            width:viewportWidth,
            height:viewportHeight
        }
        : overscanDimensions(
            viewportWidth,
            viewportHeight,
            CAMERA.maxRoll
        );

    const W=dimensions.width;
    const H=dimensions.height;

    if(canvas.width!==W)
        canvas.width=W;

    if(canvas.height!==H)
        canvas.height=H;

    renderer.viewportWidth=viewportWidth;

    canvas.style.width=
        (100*W/viewportWidth)+"vw";

    canvas.style.height=
        (100*H/viewportHeight)+"vh";
}

resize();
window.addEventListener("resize",resize);


function enterRoom(
    id,
    remember=true,
    arrivalFrom=null
) {
    if (!rooms[id]) return;

    if (room && remember)
        history.push(room.id);

    const previousRoom =
        arrivalFrom ?? room?.id ?? null;

    vestibule = null;

    room = rooms[id];

    const architecture = buildArchitecture(
        room,
        rooms,
        manuscripts
    );

    grid = architecture.grid;
    atmosphere = architecture.style;
    objects = architecture.objects;
    size = architecture.width;

    Object.assign(
        player,
        doorwayArrival(architecture,previousRoom)
    );

    $("room").textContent = room.title;

    $("status").textContent =
        architecture.style.name + " · " +
        room.display_manuscripts.length + " manuscripts · " +
        objects.filter(o=>o.type==="shelf").length +
        " shelves · " +
        room.doors.length + " connections";

    target = null;
}


function enterVestibule(destination) {
    if(vestibule || !room)
        return;

    if(!rooms[destination])
        return;

    const origin=room.id;

    if(origin===destination)
        return;

    const architecture=
        buildVestibule(origin,destination);

    vestibule={
        ...architecture,
        origin,
        destination
    };

    grid=architecture.grid;
    atmosphere=architecture.style;

    objects=architecture.objects.map(
        object=>({
            ...object,
            label:rooms[object.id].title,
            destination:rooms[object.id].title,
            manuscripts:
                rooms[object.id].display_manuscripts
                    ?.length ?? 0,
            connections:
                rooms[object.id].doors?.length ?? 0
        })
    );

    size=architecture.width;

    Object.assign(
        player,
        architecture.arrivals[origin]
    );

    keys.clear();
    stopCamera(player);

    $("room").textContent=
        "Connecting Vestibule";

    $("status").textContent=
        rooms[origin].title +
        " ↔ " +
        rooms[destination].title;

    target=null;
}


function leaveVestibule(destination) {
    if(!vestibule)
        return;

    const passage=vestibule;

    if(!passage.endpoints.includes(destination))
        return;

    const returning=
        destination===passage.origin;

    const arrivalFrom=returning
        ? passage.destination
        : passage.origin;

    keys.clear();
    stopCamera(player);

    enterRoom(
        destination,
        !returning,
        arrivalFrom
    );
}


function activateDoor(destination) {
    if(vestibule) {
        leaveVestibule(destination);
    } else {
        enterVestibule(destination);
    }
}


function wall(x,y) {
    const ix=Math.floor(x);
    const iy=Math.floor(y);

    return (grid[iy]?.[ix] ?? 1)!==0;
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

    const depth = renderer.render(grid, player, atmosphere);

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

        const elevation=objectHeight(obj);

        const objectTop=
            renderer.horizon -
            projection.scale*(
                elevation -
                renderer.geometry.eyeHeight
            );

        const objectBottom=
            renderer.horizon +
            projection.scale*
                renderer.geometry.eyeHeight;

        const verticallyAligned=
            H/2>=objectTop &&
            H/2<=objectBottom;


        if (
            verticallyAligned &&
            projection.distance < 2.5 &&
            Math.abs(projection.angle) < 0.35 &&
            projection.distance < best
        ) {
            best = projection.distance;
            target = obj;
        }
    }

    // Draw distant labels before nearer labels.
    visible.sort((a,b)=>{
        if (a.obj === target) return -1;
        if (b.obj === target) return 1;

        return a.projection.depth -
               b.projection.depth;
    });

    const occupiedLabels=[];

    for (const {obj, projection:p} of visible) {
        const door=obj.type==="door";
        const selected=obj===target;

        if (!door && p.distance>9 && !selected)
            continue;

        const label=obj.label.length>55
            ? obj.label.slice(0,52)+"..."
            : obj.label;

        const fontSize=Math.max(
            10,Math.min(16,p.scale*0.12)
        );

        ctx.font=door
            ? `bold ${fontSize}px Georgia`
            : `${fontSize}px Georgia`;

        const elevation=objectHeight(obj);

        const y=Math.max(
            28,
            renderer.horizon -
            p.scale*(
                elevation -
                renderer.geometry.eyeHeight
            ) - 10
        );

        const width=ctx.measureText(label).width+20;
        const height=fontSize+12;

        const bounds={
            left:p.x-width/2,
            right:p.x+width/2,
            top:y-height/2,
            bottom:y+height/2
        };

        const overlaps=occupiedLabels.some(other=>
            bounds.left < other.right+4 &&
            bounds.right > other.left-4 &&
            bounds.top < other.bottom+4 &&
            bounds.bottom > other.top-4
        );

        if (overlaps && !selected)
            continue;

        occupiedLabels.push(bounds);


        ctx.fillStyle=door
            ? "#14291fed"
            : "#30261bed";

        ctx.fillRect(
            p.x-width/2,
            y-height/2,
            width,height
        );

        ctx.strokeStyle=selected
            ? "#f3dfa2"
            : door ? "#829f87" : "#a28a5e";

        ctx.lineWidth=selected?2:1;

        ctx.strokeRect(
            p.x-width/2,
            y-height/2,
            width,height
        );

        ctx.fillStyle=door
            ? "#d0e5d3"
            : "#e5d4ad";

        ctx.textBaseline="middle";
        ctx.fillText(label,p.x,y);
        ctx.textBaseline="alphabetic";
        ctx.lineWidth=1;
    }

    $("hint").textContent = target
        ? (
            target.type==="door" &&
            target.destination
                ? "Enter — "+target.label+
                  " · "+
                  target.destination.manuscripts+
                  " manuscripts · "+
                  target.destination.connections+
                  " connections"
                : "Enter — "+target.label
        )
        : "WASD move · JKL; look · Q/E tilt · R/F height · Z reset";
}

async function inspect(obj) {
    if (!obj) return;

    if (obj.type === "shelf") {
        generation++;

        if (document.pointerLockElement)
            document.exitPointerLock();

        keys.clear(); stopCamera(player);

        browseShelf(obj,manuscripts,inspect);
        return;
    }

    if (obj.type === "book")
        session.read(obj.id);

    if (obj.type==="door") {
        activateDoor(obj.id);
        return;
    }

    const entry=manuscripts.get(obj.id);
    if (!entry) return;

    const request=++generation;

    if (document.pointerLockElement)
        document.exitPointerLock();

    keys.clear(); stopCamera(player);

    $("title").textContent=entry.title;
    $("content").textContent="Loading manuscript…";
    $("directory").replaceChildren();

    if (obj.shelf) {
        const backButton=document.createElement("button");

        backButton.textContent="Return to bookshelf";

        backButton.onclick=()=>inspect(obj.shelf);

        $("directory").append(backButton);
    }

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
    if (vestibule) {
        leaveVestibule(vestibule.origin);
        return;
    }

    if (history.length)
        enterRoom(history.pop(),false);
    else if (room.parent)
        enterRoom(room.parent,false);
}


const terminal = new ArchiveTerminal({
    rooms,
    manuscripts,
    currentRoom: () => room,
    enterRoom,
    inspect,
    entrance: world.entrance,
    getSession: () => session,
    clearKeys: () => keys.clear()
});

window.addEventListener("keydown",e=>{

    if ($("reader").open || discovery.active) return;

    if (e.key === "Tab") {
        e.preventDefault();

        if (terminal.active) {
            terminal.close();
            mapMode = false;
        } else if (mapMode) {
            mapMode = false;
            terminal.open();
        } else {
            mapMode = true;

            if (document.pointerLockElement)
                document.exitPointerLock();
        }

        keys.clear(); stopCamera(player);
        return;
    }

    if (terminal.active) return;


    const key=e.key.toLowerCase();

    if ([
        "arrowup","arrowdown",
        "arrowleft","arrowright",
        "backspace","enter"," "
    ].includes(key)) e.preventDefault();

    keys.add(key);

    if (!e.repeat && key==="c") {
        const profile=cycleCameraProfile(player);

        const notice=document.getElementById(
            "camera-profile"
        );

        if(notice)
            notice.textContent=profile.name;
    }


    if (!e.repeat && key==="z")
        resetCamera(player);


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
    if (document.pointerLockElement===canvas) {
        player.angle+=e.movementX*0.0025;

        player.pitch=clamp(
            player.pitch-e.movementY*0.0025,
            -CAMERA.maxPitch,
            CAMERA.maxPitch
        );
    }
});

$("close").onclick=()=>$("reader").close();

$("reader").addEventListener("close",()=>{
    generation++;
    keys.clear(); stopCamera(player);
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

    keys.clear(); stopCamera(player);

    $("title").textContent=room.title;
    $("content").textContent="";
    $("directory").replaceChildren();

    for (const obj of objects) {
        const button=document.createElement("button");

        button.textContent=
            (obj.type==="door" ? "Door: " :
             obj.type==="shelf" ? "Shelf: " :
             "Book: ")+obj.label;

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


const session = new ArchiveSession(
    world.version + ":architecture-v8"
);

let lastSessionSave = 0;

function saveExploration() {
    if (vestibule)
        return;

    if (!room) return;

    session.visit(room.id,player);
    session.save();
}

window.addEventListener(
    "pagehide",
    saveExploration
);

document.addEventListener(
    "visibilitychange",
    () => {
        if (document.visibilityState === "hidden")
            saveExploration();
    }
);


function focusBook(id) {
    const object=objects.find(
        entry=>
            (entry.type==="book" &&
             entry.id===id) ||
            (entry.type==="shelf" &&
             entry.manuscripts.includes(id))
    );

    if (!object) return;

    const x=Math.floor(object.x);
    const y=Math.floor(object.y);

    const approaches=[
        [x+1.5,y+0.5],
        [x-0.5,y+0.5],
        [x+0.5,y+1.5],
        [x+0.5,y-0.5]
    ].filter(([px,py])=>{
        const r=0.22;

        return [
            [-r,-r],[-r,r],[r,-r],[r,r]
        ].every(([dx,dy])=>
            !wall(px+dx,py+dy)
        );
    });

    approaches.sort((a,b)=>
        Math.hypot(a[0]-player.x,a[1]-player.y)-
        Math.hypot(b[0]-player.x,b[1]-player.y)
    );

    if (approaches.length) {
        player.x=approaches[0][0];
        player.y=approaches[0][1];
    }

    player.angle=Math.atan2(
        object.y-player.y,
        object.x-player.x
    );
}

const discovery = new Discovery({
    rooms,
    manuscripts,
    currentRoom: () => room,
    enterRoom,
    inspect,
    focusBook,
    clearKeys: () => keys.clear()
});

$("search").onclick=()=>{
    if (!$("reader").open && !terminal.active)
        discovery.open();
};

window.addEventListener("keydown",event=>{
    if (
        event.key==="/" &&
        !event.repeat &&
        !$("reader").open &&
        !terminal.active &&
        !discovery.active
    ) {
        event.preventDefault();
        discovery.open();
    }
});

let last=performance.now();

function loop(now) {
    const dt=Math.min((now-last)/1000,0.05);
    last=now;

    if (!$("reader").open && !terminal.active && !discovery.active) {
        updateCamera(
            player,
            keys,
            dt,
            move,
            atmosphere || {}
        );
    }

    if (!terminal.active) {
        configureRenderSurface();
        render();

        const roll=mapMode ? 0 : player.roll;

        canvas.style.transform=
            `translate(-50%,-50%) rotate(${-roll}rad)`;
    } else {
        canvas.style.transform="translate(-50%,-50%)";
    }

    if (mapMode && !terminal.active) {
        renderAutomap(
            ctx,grid,player,objects,target
        );

        $("hint").textContent =
            "Automap · M first-person · Directory lists objects";
    }


    if (now-lastSessionSave >= 5000) {
        saveExploration();
        lastSessionSave=now;
    }

    requestAnimationFrame(loop);
}


const restored = session.restore(rooms);

enterRoom(
    restored?.room || world.entrance,
    false
);

if (restored) {
    const candidate=restored.player;
    const radius=0.22;

    const safe=[
        [-radius,-radius],
        [-radius,radius],
        [radius,-radius],
        [radius,radius],
        [0,0]
    ].every(([dx,dy]) =>
        !wall(
            candidate.x+dx,
            candidate.y+dy
        )
    );

    if (safe)
        Object.assign(player,candidate);
}

saveExploration();
requestAnimationFrame(loop);

