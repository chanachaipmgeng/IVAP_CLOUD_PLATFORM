import asyncio
import os
import sys

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.event import Event
from app.models.vision import VideoRecording

async def main():
    async with AsyncSessionLocal() as db:
        stmt = select(Event).where(Event.clip_url.isnot(None), Event.camera_id.isnot(None))
        result = await db.execute(stmt)
        events = result.scalars().all()
        
        clips_dir = os.environ.get("CLIPS_DIR", "/app/clips")
        inserted = 0
        
        for event in events:
            # Check if it already exists
            check_stmt = select(VideoRecording).where(VideoRecording.file_path == event.clip_url)
            existing = (await db.execute(check_stmt)).scalars().first()
            if existing:
                continue
                
            size_bytes = None
            if event.clip_url.startswith("/clips/"):
                rel_path = event.clip_url.replace("/clips/", "", 1)
                disk_path = os.path.join(clips_dir, rel_path)
                try:
                    if os.path.exists(disk_path):
                        size_bytes = os.path.getsize(disk_path)
                except Exception:
                    pass
                    
            start_time_str = None
            try:
                filename = event.clip_url.rsplit("/", 1)[-1]
                t_str = filename.split(".")[0].replace("_", ":")
                if len(t_str) == 8:
                    start_time_str = t_str
            except Exception:
                pass
                
            recording = VideoRecording(
                camera_id=event.camera_id,
                company_id=event.company_id,
                pipeline_id=event.pipeline_id,
                file_path=event.clip_url,
                start_time=start_time_str,
                size_bytes=size_bytes,
                recording_type="event"
            )
            recording.created_at = event.created_at
            db.add(recording)
            inserted += 1
            
        await db.commit()
        print(f"Successfully migrated {inserted} recordings")

if __name__ == "__main__":
    asyncio.run(main())
