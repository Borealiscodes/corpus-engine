const KEY="flyxion.icepick.session.v1";

export class ArchiveSession {
    constructor(worldVersion) {
        this.worldVersion=worldVersion;

        this.state={
            version:worldVersion,
            room:null,
            player:null,
            visited:[],
            reading:[],
            updated:null
        };

        try {
            const saved=JSON.parse(
                localStorage.getItem(KEY)
            );

            if(saved?.version===worldVersion) {
                this.state={
                    ...this.state,
                    ...saved
                };
            }
        } catch(error) {
            console.warn(
                "Session restoration unavailable",
                error
            );
        }
    }

    visit(room,player) {
        this.state.room=room;

        this.state.player={
            x:player.x,
            y:player.y,
            angle:player.angle
        };

        if(!this.state.visited.includes(room))
            this.state.visited.push(room);
    }

    read(id) {
        this.state.reading=[
            id,
            ...this.state.reading.filter(
                previous=>previous!==id
            )
        ].slice(0,100);

        this.save();
    }

    save() {
        this.state.updated=new Date().toISOString();

        try {
            localStorage.setItem(
                KEY,
                JSON.stringify(this.state)
            );
        } catch(error) {
            console.warn(
                "Session persistence unavailable",
                error
            );
        }
    }

    restore(rooms) {
        const {room,player}=this.state;

        if(!rooms[room] || !player)
            return null;

        if(![
            player.x,
            player.y,
            player.angle
        ].every(Number.isFinite))
            return null;

        return {room,player};
    }

    reset() {
        try {
            localStorage.removeItem(KEY);
        } catch(error) {
            console.warn(error);
        }

        this.state={
            version:this.worldVersion,
            room:null,
            player:null,
            visited:[],
            reading:[],
            updated:null
        };
    }
}
