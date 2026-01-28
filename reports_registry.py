"""
Reports Registry - Tracks all generated property reports
"""
import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

REPORTS_DB_PATH = Path(__file__).parent / "reports_registry.db"

def init_reports_db():
    """Initialize the reports registry database."""
    con = sqlite3.connect(str(REPORTS_DB_PATH))
    cur = con.cursor()
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id TEXT PRIMARY KEY,
            property_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            property_id INTEGER,
            file_size INTEGER,
            status TEXT DEFAULT 'completed',
            user_id INTEGER,
            username TEXT,
            job_number INTEGER,
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            duration_seconds REAL
        )
    """)
    
    # Add user_id and username columns if they don't exist (for existing databases)
    try:
        cur.execute("ALTER TABLE reports ADD COLUMN user_id INTEGER")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cur.execute("ALTER TABLE reports ADD COLUMN username TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cur.execute("ALTER TABLE reports ADD COLUMN job_number INTEGER")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Add duration tracking columns if they don't exist
    try:
        cur.execute("ALTER TABLE reports ADD COLUMN started_at TIMESTAMP")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cur.execute("ALTER TABLE reports ADD COLUMN completed_at TIMESTAMP")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cur.execute("ALTER TABLE reports ADD COLUMN duration_seconds REAL")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    con.commit()
    con.close()

def register_report(report_id: str, property_name: str, file_path: str, property_id: Optional[int] = None, user_id: Optional[int] = None, username: Optional[str] = None, status: str = 'completed', job_number: Optional[int] = None) -> bool:
    """Register a new report in the registry. Records started_at timestamp."""
    try:
        init_reports_db()
        con = sqlite3.connect(str(REPORTS_DB_PATH))
        cur = con.cursor()
        
        # Get file size
        file_size = 0
        if Path(file_path).exists():
            file_size = Path(file_path).stat().st_size
        
        # If job_number not provided, get the next job number for this user
        if job_number is None:
            if user_id is not None:
                cur.execute("""
                    SELECT COALESCE(MAX(job_number), 0) + 1 
                    FROM reports 
                    WHERE user_id = ?
                """, (user_id,))
                result = cur.fetchone()
                job_number = result[0] if result else 1
            else:
                job_number = 1
        
        # Record start time when registering
        from datetime import datetime
        started_at = datetime.now().isoformat()
        
        cur.execute("""
            INSERT OR REPLACE INTO reports 
            (report_id, property_name, file_path, property_id, file_size, status, user_id, username, job_number, started_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (report_id, property_name, file_path, property_id, file_size, status, user_id, username, job_number, started_at))
        
        con.commit()
        con.close()
        return True
    except Exception as e:
        print(f"[Reports Registry] Error registering report: {e}")
        return False

def update_report_status(report_id: str, status: str, file_path: Optional[str] = None, property_name: Optional[str] = None) -> bool:
    """Update the status of a report. Optionally update property_name. Records completed_at and duration when status is 'completed'."""
    try:
        init_reports_db()
        con = sqlite3.connect(str(REPORTS_DB_PATH))
        cur = con.cursor()
        
        # If status is 'completed', record completion time and calculate duration
        completed_at = None
        duration_seconds = None
        if status == 'completed':
            from datetime import datetime
            completed_at = datetime.now().isoformat()
            
            # Get started_at to calculate duration
            cur.execute("SELECT started_at FROM reports WHERE report_id = ?", (report_id,))
            row = cur.fetchone()
            if row and row[0]:
                try:
                    started_at_str = row[0]
                    started_at = datetime.fromisoformat(started_at_str)
                    completed_at_dt = datetime.fromisoformat(completed_at)
                    duration_seconds = (completed_at_dt - started_at).total_seconds()
                except (ValueError, TypeError) as e:
                    print(f"[Reports Registry] Error calculating duration: {e}")
        
        if file_path and property_name:
            # Update file path, size, property name, and completion time/duration
            file_size = 0
            if Path(file_path).exists():
                file_size = Path(file_path).stat().st_size
            if status == 'completed' and completed_at is not None:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, file_path = ?, file_size = ?, property_name = ?, completed_at = ?, duration_seconds = ?
                    WHERE report_id = ?
                """, (status, file_path, file_size, property_name, completed_at, duration_seconds, report_id))
            else:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, file_path = ?, file_size = ?, property_name = ?
                    WHERE report_id = ?
                """, (status, file_path, file_size, property_name, report_id))
        elif file_path:
            # Update file path and size if provided
            file_size = 0
            if Path(file_path).exists():
                file_size = Path(file_path).stat().st_size
            if status == 'completed' and completed_at is not None:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, file_path = ?, file_size = ?, completed_at = ?, duration_seconds = ?
                    WHERE report_id = ?
                """, (status, file_path, file_size, completed_at, duration_seconds, report_id))
            else:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, file_path = ?, file_size = ?
                    WHERE report_id = ?
                """, (status, file_path, file_size, report_id))
        elif property_name:
            # Update property name only
            if status == 'completed' and completed_at is not None:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, property_name = ?, completed_at = ?, duration_seconds = ?
                    WHERE report_id = ?
                """, (status, property_name, completed_at, duration_seconds, report_id))
            else:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, property_name = ?
                    WHERE report_id = ?
                """, (status, property_name, report_id))
        else:
            # Update status only
            if status == 'completed' and completed_at is not None:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?, completed_at = ?, duration_seconds = ?
                    WHERE report_id = ?
                """, (status, completed_at, duration_seconds, report_id))
            else:
                cur.execute("""
                    UPDATE reports 
                    SET status = ?
                    WHERE report_id = ?
                """, (status, report_id))
        
        con.commit()
        con.close()
        return True
    except Exception as e:
        print(f"[Reports Registry] Error updating report status: {e}")
        return False

def get_all_reports(limit: int = 100, user_id: Optional[int] = None) -> List[Dict]:
    """Get all reports, most recent first. If user_id is provided, filter by user."""
    try:
        init_reports_db()
        con = sqlite3.connect(str(REPORTS_DB_PATH))
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        
        if user_id is not None:
            cur.execute("""
                SELECT report_id, property_name, file_path, created_at, property_id, file_size, status, user_id, username, job_number, started_at, completed_at, duration_seconds
                FROM reports
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (user_id, limit))
        else:
            cur.execute("""
                SELECT report_id, property_name, file_path, created_at, property_id, file_size, status, user_id, username, job_number, started_at, completed_at, duration_seconds
                FROM reports
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))
        
        rows = cur.fetchall()
        con.close()
        
        reports = []
        for row in rows:
            # Handle user_id and username - they might not exist in older databases
            user_id = None
            username = 'Unknown'
            try:
                user_id = row['user_id']
            except (KeyError, IndexError):
                pass
            
            try:
                username = row['username'] or 'Unknown'
            except (KeyError, IndexError):
                pass
            
            # Handle job_number - might not exist in older databases
            job_number = None
            try:
                job_number = row['job_number']
            except (KeyError, IndexError):
                pass
            
            # Handle duration fields - they might not exist in older databases
            started_at = None
            completed_at = None
            duration_seconds = None
            try:
                started_at = row['started_at']
            except (KeyError, IndexError):
                pass
            
            try:
                completed_at = row['completed_at']
            except (KeyError, IndexError):
                pass
            
            try:
                duration_seconds = row['duration_seconds']
            except (KeyError, IndexError):
                pass
            
            reports.append({
                'report_id': row['report_id'],
                'property_name': row['property_name'],
                'file_path': row['file_path'],
                'created_at': row['created_at'],
                'property_id': row['property_id'],
                'file_size': row['file_size'],
                'status': row['status'],
                'user_id': user_id,
                'username': username,
                'job_number': job_number,
                'started_at': started_at,
                'completed_at': completed_at,
                'duration_seconds': duration_seconds,
                'exists': Path(row['file_path']).exists()
            })
        
        return reports
    except Exception as e:
        print(f"[Reports Registry] Error getting reports: {e}")
        return []

def get_report(report_id: str) -> Optional[Dict]:
    """Get a specific report by ID."""
    try:
        init_reports_db()
        con = sqlite3.connect(str(REPORTS_DB_PATH))
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        
        cur.execute("""
            SELECT report_id, property_name, file_path, created_at, property_id, file_size, status, user_id, username, job_number, started_at, completed_at, duration_seconds
            FROM reports
            WHERE report_id = ?
        """, (report_id,))
        
        row = cur.fetchone()
        con.close()
        
        if row:
            # Handle user_id and username - they might not exist in older databases
            user_id = None
            username = 'Unknown'
            try:
                user_id = row['user_id']
            except (KeyError, IndexError):
                pass
            
            try:
                username = row['username'] or 'Unknown'
            except (KeyError, IndexError):
                pass
            
            # Handle job_number - might not exist in older databases
            job_number = None
            try:
                job_number = row['job_number']
            except (KeyError, IndexError):
                pass
            
            # Handle duration fields - they might not exist in older databases
            started_at = None
            completed_at = None
            duration_seconds = None
            try:
                started_at = row['started_at']
            except (KeyError, IndexError):
                pass
            
            try:
                completed_at = row['completed_at']
            except (KeyError, IndexError):
                pass
            
            try:
                duration_seconds = row['duration_seconds']
            except (KeyError, IndexError):
                pass
            
            return {
                'report_id': row['report_id'],
                'property_name': row['property_name'],
                'file_path': row['file_path'],
                'created_at': row['created_at'],
                'property_id': row['property_id'],
                'file_size': row['file_size'],
                'status': row['status'],
                'user_id': user_id,
                'username': username,
                'job_number': job_number,
                'started_at': started_at,
                'completed_at': completed_at,
                'duration_seconds': duration_seconds,
                'exists': Path(row['file_path']).exists()
            }
        return None
    except Exception as e:
        print(f"[Reports Registry] Error getting report: {e}")
        return None

def delete_report(report_id: str) -> bool:
    """Delete a report from the registry."""
    try:
        init_reports_db()
        con = sqlite3.connect(str(REPORTS_DB_PATH))
        cur = con.cursor()
        
        cur.execute("DELETE FROM reports WHERE report_id = ?", (report_id,))
        
        con.commit()
        con.close()
        return True
    except Exception as e:
        print(f"[Reports Registry] Error deleting report: {e}")
        return False

def clear_all_reports() -> bool:
    """Clear all reports from the registry (used on server startup)."""
    try:
        init_reports_db()
        con = sqlite3.connect(str(REPORTS_DB_PATH))
        cur = con.cursor()
        
        cur.execute("DELETE FROM reports")
        
        con.commit()
        con.close()
        print("[Reports Registry] All reports cleared from database")
        return True
    except Exception as e:
        print(f"[Reports Registry] Error clearing reports: {e}")
        return False

# Initialize on import
init_reports_db()

