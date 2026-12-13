import assert from "node:assert/strict";

import {
    DOORWAY,
    doorwaySurface
} from "../observatory/spatial/js/doorways.js";

const hit={
    distance:2,
    exit:3,
    side:0,
    textureU:0.5,
    material:2
};

const centre=doorwaySurface(hit,0);

assert.equal(centre.frame,false);
assert.equal(centre.recessed,true);

assert.ok(
    Math.abs(
        centre.distance -
        (2+DOORWAY.recess)
    ) < 1e-10
);

const jamb=doorwaySurface(
    {...hit,textureU:0.05},
    0
);

assert.equal(jamb.frame,true);

const shallow=doorwaySurface(
    {...hit,exit:2.1},
    0
);

assert.equal(shallow.frame,true);

let samples=0;
let recessed=0;
let framed=0;

for(let i=-80;i<=80;i++) {
    const angle=i*Math.PI/180;

    for(let j=0;j<=100;j++) {
        const result=doorwaySurface(
            {...hit,textureU:j/100},
            angle
        );

        assert.ok(
            Number.isFinite(result.distance)
        );

        assert.ok(
            result.distance>=hit.distance
        );

        assert.ok(
            result.distance<=hit.exit
        );

        assert.ok(
            result.textureU>=0 &&
            result.textureU<=1
        );

        samples++;

        if(result.recessed)
            recessed++;

        if(result.frame)
            framed++;
    }
}

console.log(JSON.stringify({
    samples,
    recessed,
    framed,
    passed:true
},null,2));
