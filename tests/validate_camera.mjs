import assert from "node:assert/strict";

import {
    CAMERA,
    initialiseCamera,
    updateCamera,
    resetCamera,
    stopCamera,
    cameraProfile,
    cycleCameraProfile,
    approach
} from "../observatory/spatial/js/camera.js";

const player={x:5,y:5,angle:0};

initialiseCamera(player);

let largestStep=0;

function move(dx,dy) {
    largestStep=Math.max(
        largestStep,
        Math.hypot(dx,dy)
    );

    player.x+=dx;
    player.y+=dy;
}

function hold(seconds,...keys) {
    const frames=Math.round(seconds*60);

    for(let i=0;i<frames;i++) {
        updateCamera(
            player,
            new Set(keys),
            1/60,
            move
        );
    }
}

hold(0.5,"w");
assert.ok(player.x>5);

stopCamera(player);

const previousY=player.y;

hold(0.5,"d");
assert.ok(player.y>previousY);

stopCamera(player);

hold(0.5,"j");
assert.ok(player.angle<0);

stopCamera(player);

const previousAngle=player.angle;

hold(0.5,";");
assert.ok(player.angle>previousAngle);

resetCamera(player);

hold(0.5,"l");
assert.ok(player.pitch>0);

resetCamera(player);

hold(0.5,"k");
assert.ok(player.pitch<0);

resetCamera(player);

hold(0.5,"arrowup");
assert.ok(player.pitch>0);

resetCamera(player);

hold(0.5,"arrowdown");
assert.ok(player.pitch<0);

resetCamera(player);

hold(0.5,"q");
assert.ok(player.roll<0);

resetCamera(player);

hold(0.5,"e");
assert.ok(player.roll>0);

resetCamera(player);

hold(0.5,"r");
assert.ok(player.eyeHeight>CAMERA.standing);

hold(3,"f");

assert.equal(
    player.eyeHeight,
    CAMERA.crouching
);

hold(3,"l");

assert.equal(
    player.pitch,
    CAMERA.maxPitch
);

resetCamera(player);

assert.equal(player.pitch,0);
assert.equal(player.roll,0);
assert.equal(player.eyeHeight,CAMERA.standing);

// Profile selection.

assert.equal(
    cameraProfile(player).name,
    "Exploration"
);

assert.equal(
    cycleCameraProfile(player).name,
    "Traversal"
);

hold(1,"w","shift");

assert.ok(largestStep<=0.080001);

assert.equal(
    cycleCameraProfile(player).name,
    "Precision"
);

assert.equal(
    cycleCameraProfile(player).name,
    "Exploration"
);

// Motion must stop immediately when requested.

stopCamera(player);

const stationary={...player};

hold(1);

assert.deepEqual(player,stationary);

// Exponential response should compose across
// different timestep subdivisions.

const whole=approach(0,3,16,0.1);

const halves=approach(
    approach(0,3,16,0.05),
    3,16,0.05
);

assert.ok(
    Math.abs(whole-halves)<1e-10
);

// Releasing movement should converge to rest.

hold(1,"w");
hold(1);

const settled={...player};

hold(1);

assert.deepEqual(player,settled);

console.log(JSON.stringify({
    translation:true,
    strafing:true,
    yaw:true,
    pitch:true,
    roll:true,
    elevation:true,
    posture_reset:true,
    movement_profiles:3,
    acceleration:true,
    deceleration:true,
    timestep_composition:true,
    collision_subdivision:true,
    stationary_reading:true,
    largest_collision_step:largestStep,
    passed:true
},null,2));
