const directions={
    north:{dx:0,dy:1,angle:Math.PI/2},
    south:{dx:0,dy:-1,angle:-Math.PI/2},
    west:{dx:1,dy:0,angle:0},
    east:{dx:-1,dy:0,angle:Math.PI}
};

function clear(grid,x,y,radius=0.22) {
    for(const dx of [-radius,radius]) {
        for(const dy of [-radius,radius]) {
            if(
                grid[Math.floor(y+dy)]?.[
                    Math.floor(x+dx)
                ]!==0
            ) return false;
        }
    }

    return true;
}

export function doorwayArrival(
    architecture,previousRoom
) {
    if(!previousRoom)
        return architecture.spawn;

    const door=architecture.objects.find(
        object=>
            object.type==="door" &&
            object.id===previousRoom
    );

    if(!door)
        return architecture.spawn;

    const direction=directions[door.side];

    if(!direction)
        return architecture.spawn;

    for(const distance of [1.1,1.4,1.8,2.1]) {
        const x=door.x+direction.dx*distance;
        const y=door.y+direction.dy*distance;

        if(clear(architecture.grid,x,y)) {
            return {
                x,y,
                angle:direction.angle
            };
        }
    }

    return architecture.spawn;
}
