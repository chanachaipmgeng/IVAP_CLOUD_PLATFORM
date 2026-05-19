import os
import shutil
from uuid import uuid4

def test_nvr_scanning():
    camera_id = str(uuid4())
    date = "2026-04-16"
    clips_dir = "test_clips"
    target_dir = os.path.join(clips_dir, camera_id, date)
    
    os.makedirs(target_dir, exist_ok=True)
    
    # Create mock files
    mock_files = ["10_00_00.mp4", "10_15_00.mp4", "09_30_00.mp4"]
    for f in mock_files:
        with open(os.path.join(target_dir, f), "w") as f_out:
            f_out.write("mock data")
            
    print(f"Created mock recordings in {target_dir}")
    
    # Simulate API logic
    chunks = []
    if os.path.isdir(target_dir):
        for f in os.listdir(target_dir):
            if f.endswith((".mp4", ".ts", ".webm", ".mkv")):
                file_path = os.path.join(target_dir, f)
                path_stat = os.stat(file_path)
                try:
                    start_time_str = f.split(".")[0].replace("_", ":")
                    if len(start_time_str) == 8:
                        pass
                    else:
                        start_time_str = "00:00:00"
                except Exception:
                    start_time_str = "00:00:00"
                    
                chunks.append({
                    "filename": f,
                    "path": f"/clips/{camera_id}/{date}/{f}",
                    "start_time": start_time_str,
                    "size_bytes": path_stat.st_size
                })
    
    chunks.sort(key=lambda x: x["start_time"])
    
    print("\nScanned Chunks (Sorted):")
    for c in chunks:
        print(f" - {c['start_time']}: {c['filename']} ({c['size_bytes']} bytes)")
        
    # Cleanup
    shutil.rmtree(clips_dir)
    print("\nCleanup complete.")

if __name__ == "__main__":
    test_nvr_scanning()
