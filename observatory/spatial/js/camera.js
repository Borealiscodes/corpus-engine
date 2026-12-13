export const CAMERA = Object.freeze({
    standing: 0.625,
    crouching: 0.32,
    elevated: 1.15,

    walkingSpeed: 3,
    runningSpeed: 5,

    yawSpeed: 1.8,
    pitchSpeed: 1.1,
    rollSpeed: 0.6,
    elevationSpeed: 0.8,

    maxPitch: Math.PI/3,
    maxRoll: Math.PI/6
});

export const PROFILES = Object.freeze([
    {
        name:"Precision",
        speed:1.25,
        yaw:0.85,
        pitch:0.65
    },
    {
        name:"Exploration",
        speed:3.00,
        yaw:1.80,
        pitch:1.10
    },
    {
        name:"Traversal",
        speed:6.00,
        yaw:2.40,
        pitch:1.50
    }
]);

const dynamics = new WeakMap();

export function clamp(value,min,max) {
    return Math.max(min,Math.min(max,value));
}

function state(player) {
    if (!dynamics.has(player)) {
        dynamics.set(player,{
            forward:0,
            lateral:0,
            yaw:0,
            pitch:0,
            roll:0,
            elevation:0,
            profile:1
        });
    }

    return dynamics.get(player);
}

export function stopCamera(player) {
    const s=state(player);

    for(const key of [
        "forward",
        "lateral",
        "yaw",
        "pitch",
        "roll",
        "elevation"
    ]) {
        s[key]=0;
    }
}

export function initialiseCamera(player) {
    player.pitch=0;
    player.roll=0;
    player.eyeHeight=CAMERA.standing;

    stopCamera(player);
}

export function resetCamera(player) {
    initialiseCamera(player);
}

export function cameraProfile(player) {
    return PROFILES[state(player).profile];
}

export function cycleCameraProfile(player) {
    const s=state(player);

    s.profile=(s.profile+1)%PROFILES.length;

    stopCamera(player);

    return cameraProfile(player);
}

export function approach(
    current,target,rate,dt
) {
    const weight=1-Math.exp(-rate*dt);

    const result=
        current+(target-current)*weight;

    return Math.abs(result-target)<0.001
        ? target
        : result;
}

export function updateCamera(
    player,keys,dt,move,atmosphere={}
) {
    dt=clamp(dt,0,0.05);

    const s=state(player);
    const profile=cameraProfile(player);

    const axis=(positive,negative)=>
        Number(positive.some(k=>keys.has(k))) -
        Number(negative.some(k=>keys.has(k)));

    const speed=profile.speed *
        (keys.has("shift") ? 5/3 : 1);

    let forward=axis(["w"],["s"]);
    let lateral=axis(["d"],["a"]);

    if(forward && lateral) {
        forward*=Math.SQRT1_2;
        lateral*=Math.SQRT1_2;
    }

    const desired={
        forward:forward*speed,
        lateral:lateral*speed,

        yaw:axis(
            [";","arrowright"],
            ["j","arrowleft"]
        )*profile.yaw,

        pitch:axis(
            ["l","arrowup"],
            ["k","arrowdown"]
        )*profile.pitch,

        roll:axis(
            ["e"],["q"]
        )*CAMERA.rollSpeed,

        elevation:axis(
            ["r"],["f"]
        )*CAMERA.elevationSpeed
    };

    for(const key of Object.keys(desired)) {
        const target=desired[key];

        // Angular movement responds immediately.
        if (
            key==="yaw" ||
            key==="pitch" ||
            key==="roll"
        ) {
            s[key]=target;
            continue;
        }

        const rate=target===0
            ? 30
            : 16;

        s[key]=approach(
            s[key],target,rate,dt
        );
    }

    player.angle+=s.yaw*dt;

    player.pitch=clamp(
        player.pitch+s.pitch*dt,
        -CAMERA.maxPitch,
        CAMERA.maxPitch
    );

    player.roll=clamp(
        player.roll+s.roll*dt,
        -CAMERA.maxRoll,
        CAMERA.maxRoll
    );

    const ceiling=
        atmosphere.ceilingHeight || 2.65;

    player.eyeHeight=clamp(
        player.eyeHeight+s.elevation*dt,
        CAMERA.crouching,
        Math.min(
            CAMERA.elevated,
            ceiling-0.2
        )
    );

    const dx=(
        Math.cos(player.angle)*s.forward -
        Math.sin(player.angle)*s.lateral
    )*dt;

    const dy=(
        Math.sin(player.angle)*s.forward +
        Math.cos(player.angle)*s.lateral
    )*dt;

    // Subdivide fast movements to avoid
    // tunnelling through collision boundaries.

    const steps=Math.max(
        1,
        Math.ceil(Math.hypot(dx,dy)/0.08)
    );

    for(let i=0;i<steps;i++) {
        move(dx/steps,dy/steps);
    }
}
