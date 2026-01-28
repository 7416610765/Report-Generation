# Property Valuation Report Generator - Complete Workflow

## System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    Flask Web Application                        │
│                    (web_app.py)                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐        │
│  │  Upload UI   │  │  Dashboard   │  │  Auth System │        │
│  │  (app.html)  │  │(dashboard.html)│  │   (auth.py)  │        │
│  └──────────────┘  └──────────────┘  └──────────────┘        │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              Sequential Processing Queue                        │
│              (FIFO - First In First Out)                        │
│              process_report_queue()                             │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              Report Generation Pipeline                         │
│              (main.py → generate_report_from_files)             │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              Databases                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐        │
│  │  users.db    │  │reports_registry│ │property_valuations│    │
│  │  (Auth)     │  │   .db         │ │     .db        │        │
│  └──────────────┘  └──────────────┘  └──────────────┘        │
└─────────────────────────────────────────────────────────────────┘
```

---

## Detailed Workflow Steps

### **PHASE 1: System Initialization**

1. **Server Startup** (`web_app.py`)
   - Flask server starts on `http://127.0.0.1:5001`
   - Clears previous session data (reports, logs, timings)
   - Initializes databases:
     - `users.db` (authentication)
     - `reports_registry.db` (report metadata)
     - `property_valuations.db` (property data - 10 tables)
   - Starts sequential processing queue worker thread
   - Opens browser automatically to upload page

---

### **PHASE 2: User Authentication**

2. **User Registration/Login** (`auth.py`)
   ```
   New User:
   - Sign up → Username, Email, Password
   - Password hashed (SHA-256) → Stored in users.db
   
   Existing User:
   - Login → Credentials verified
   - Session created → Stores user_id, username, session_id
   ```

3. **Session Management**
   - Flask session stores authentication state
   - Protected routes require `@login_required` decorator
   - User-specific data isolation

---

### **PHASE 3: File Upload**

4. **Upload Interface** (`app.html`)
   ```
   User Action:
   - Selects property documents (PDF, TXT)
   - Selects property images (JPG, PNG, BMP, TIFF, WEBP)
   - Can upload mixed files together
   - All files in one upload = One property
   ```

5. **File Processing** (`web_app.py` → `upload_files()`)
   ```
   Steps:
   1. Files saved to: {temp_dir}/property_uploads/{session_id}/Property/
      ├── documents/  (PDFs, TXT files)
      └── images/    (JPG, PNG, etc.)
   
   2. Files categorized by extension
   3. Success message: "✅ X files are successfully uploaded"
   4. Report queued for processing
   ```

---

### **PHASE 4: Report Registration**

6. **Immediate Registration** (`reports_registry.py`)
   ```
   Generated:
   - report_id (UUID)
   - job_number (sequential per user: 1, 2, 3...)
   - status: 'processing'
   - started_at timestamp
   - user_id, username
   
   Stored in: reports_registry.db
   ```

7. **Queue Addition**
   ```
   Report task added to FIFO queue:
   {
     'report_id': uuid,
     'documents': [file_paths],
     'images': [file_paths],
     'property_name': 'Property',
     'upload_dir': path,
     'job_number': 1,
     'status_callback': function
   }
   ```

---

### **PHASE 5: Sequential Processing**

8. **Queue Worker** (`web_app.py` → `process_report_queue()`)
   ```
   Worker Thread:
   - Continuously checks queue
   - Processes reports ONE AT A TIME (FIFO)
   - Job 1 → Job 2 → Job 3 (in order)
   - No parallel processing (prevents conflicts)
   ```

---

### **PHASE 6: Report Generation Pipeline**

9. **Step 1: Text Extraction** (`main.py` → `generate_report_from_files()`)
   ```
   Process:
   - Extract text from PDFs using extract_text.py
     (Cascade: pdf2image → pypdfium2 → PyMuPDF)
   - Read TXT files directly
   - Track PDFs with no extractable text
   
   Output:
   - output/{property_name}_extracted_text.txt (human-readable)
   - output/{property_name}_extracted_text.json (structured)
   - List of PDFs to send as images to LLM
   ```

10. **Step 2: LLM Processing** (`main.py` → `extract_info_with_gpt4o()`)
    ```
    Sends to GPT-4.1 Vision API:
    - Extracted text context
    - PDFs without text (converted to images)
    - All uploaded images
    
    LLM Extracts:
    - Buyer/Seller names
    - Property address, city, locality
    - Property value, reference number
    - Area details, construction details
    - All structured property data
    
    Returns: JSON with complete property information
    ```

11. **Step 3: Image Selection** (`main.py` → `select_best_images_with_llm()`)
    ```
    Process:
    - LLM analyzes all images
    - Selects best 5 images for report
    - Identifies location map (Google Maps, satellite, etc.)
    - Prioritizes by filename keywords, then LLM analysis
    ```

12. **Step 4: Database Save** (`main.py` → `save_to_sqlite_database()`)
    ```
    Saves to property_valuations.db (10 tables):
    1. property (main table)
    2. property_area_details
    3. property_setback_details
    4. property_projection_details
    5. property_construction_details
    6. comparables
    7. market_value_details
    8. pricing_additional_charges
    9. documents_list
    10. audit_trail
    
    Returns: property_id
    ```

13. **Step 5: Comparables Matching** (`db_comparables.py` → `find_similar_properties_from_db()`)
    ```
    Search Criteria:
    - PRIMARY: Pincode, Locality/Sub-locality
    - SECONDARY: Land Area, Actual Area, Year, Bedrooms
    
    Result:
    - Comparable #1 = Subject property (always)
    - Comparable #2 = Best database match (if available)
    - Merged into structured data
    ```

14. **Step 6: PDF Generation** (`report_builder.py` → `build_report_pdf()`)
    ```
    Generates PDF:
    - CBRE-style formatting
    - Property details, images, location map
    - Comparables table
    - All extracted information
    
    Output: output/{property_name}_valuation_report.pdf
    ```

15. **Step 7: Final Database Update**
    ```
    Updates:
    - Comparables saved to database
    - All data persisted
    ```

---

### **PHASE 7: Real-Time Logging**

16. **Dashboard Updates** (`dashboard.html`)
    ```
    Server-Sent Events (SSE):
    - Real-time log streaming
    - Updates every 300ms
    - Shows timestamps, durations, status messages
    - Logs persist across multiple report generations
    ```

17. **Log Display**
    ```
    Features:
    - Time-series graph (Chart.js)
    - Search/filter functionality
    - Log details panel with timestamps
    - Duration tracking for each step
    ```

---

### **PHASE 8: Report Completion**

18. **Completion Process** (`web_app.py` → `process_report_queue()`)
    ```
    Updates:
    - Status: 'processing' → 'completed'
    - completed_at timestamp recorded
    - duration_seconds calculated
    - Property name extracted from structured data
    - Report registry updated with final file_path
    
    Logs: "✅ Job X is completed"
    Cleans up: Upload directory removed
    ```

---

### **PHASE 9: Dashboard Display**

19. **Reports List** (`dashboard.html`)
    ```
    Shows (User-Specific):
    - Property Name (extracted from documents)
    - Uploaded By (username)
    - Status (processing/completed/error)
    - Duration (formatted: "12m 21s")
    - Created At timestamp
    ```

20. **Header Information**
    ```
    Completed Jobs: "Job 1 • Job 2 • Job 3"
    
    Report Generation Times:
    "Job 1 is completed — Property Name — 12m 21s"
    "Job 2 is completed — Another Property — 8m 45s"
    ```

---

### **PHASE 10: Report Access**

21. **View/Download** (`web_app.py`)
    ```
    Endpoints:
    - /api/reports/<report_id>/view
      → Displays PDF in browser
    
    - /api/reports/<report_id>/download
      → Downloads PDF file
    
    Files stored in: output/ directory
    Paths tracked in: reports_registry.db
    ```

---

## Data Flow Diagram

```
┌─────────────┐
│   User      │
│  Uploads    │
│   Files     │
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────┐
│  Flask Web App (web_app.py)          │
│  ┌─────────────────────────────────┐ │
│  │ 1. Save files to temp directory│ │
│  │ 2. Register report              │ │
│  │ 3. Add to processing queue      │ │
│  └─────────────────────────────────┘ │
└──────┬──────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────┐
│  Sequential Queue (FIFO)            │
│  ┌─────────────────────────────────┐ │
│  │ Job 1 → Job 2 → Job 3           │ │
│  │ (One at a time)                 │ │
│  └─────────────────────────────────┘ │
└──────┬──────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────┐
│  Report Generation (main.py)        │
│  ┌─────────────────────────────────┐ │
│  │ 1. Extract text                 │ │
│  │ 2. LLM processing                │ │
│  │ 3. Image selection               │ │
│  │ 4. Database save                 │ │
│  │ 5. Comparables matching          │ │
│  │ 6. PDF generation                │ │
│  └─────────────────────────────────┘ │
└──────┬──────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────┐
│  Output & Storage                   │
│  ┌─────────────────────────────────┐ │
│  │ • PDF report (output/)          │ │
│  │ • property_valuations.db         │ │
│  │ • reports_registry.db            │ │
│  │ • Real-time logs (dashboard)    │ │
│  └─────────────────────────────────┘ │
└──────────────────────────────────────┘
```

---

## Key Features

✅ **Sequential Processing**: Reports processed one at a time in order  
✅ **User Isolation**: Each user sees only their reports  
✅ **Real-Time Updates**: Live logs via Server-Sent Events  
✅ **Persistent Logs**: Logs accumulate across multiple runs  
✅ **Job Tracking**: Sequential job numbers per user  
✅ **Duration Tracking**: Time taken for each report  
✅ **Property Name Extraction**: Dynamic extraction from document content  
✅ **Comparables Matching**: Automatic similar property finding  
✅ **Multi-Format Support**: PDFs, TXT, images (JPG, PNG, etc.)  
✅ **Comprehensive Database**: 10-table structure for property data  

---

## File Structure

```
generate_report/
├── web_app.py              # Flask application, routing, queue management
├── main.py                 # Report generation pipeline
├── auth.py                 # User authentication
├── reports_registry.py     # Report metadata management
├── report_builder.py       # PDF generation
├── extract_text.py         # Text extraction from PDFs
├── comparables.py          # Comparables matching logic
├── db_comparables.py       # Database comparables search
├── performance_tracker.py  # Logging and timing
├── dashboard_api.py        # Dashboard API endpoints
├── create_comprehensive_database.py  # Database schema
├── templates/
│   ├── app.html           # Upload interface (React)
│   ├── dashboard.html     # Dashboard UI (React)
│   ├── login.html         # Login page (React)
│   └── signup.html        # Signup page (React)
└── output/                 # Generated reports
```

---

## Database Schema

### `users.db`
- `user_id`, `username`, `email`, `password_hash`, `created_at`

### `reports_registry.db`
- `report_id`, `property_name`, `file_path`, `status`, `user_id`, `username`, `job_number`, `started_at`, `completed_at`, `duration_seconds`, `created_at`

### `property_valuations.db` (10 tables)
1. `property` - Main property information
2. `property_area_details` - Area measurements
3. `property_setback_details` - Setback information
4. `property_projection_details` - Projections (balcony, portico, etc.)
5. `property_construction_details` - Construction details
6. `comparables` - Comparable properties
7. `market_value_details` - Market valuation
8. `pricing_additional_charges` - Additional charges
9. `documents_list` - Document references
10. `audit_trail` - Change history

---

## Error Handling

- **Validation Errors**: Invalid file types, missing files
- **LLM Errors**: API failures, timeout handling
- **Database Errors**: Transaction rollback, graceful degradation
- **File Errors**: Missing files, permission issues
- **All errors logged to dashboard with clear messages**

---

## Performance Optimizations

- **Sequential Processing**: Prevents resource conflicts
- **Efficient Queue**: FIFO ensures predictable order
- **Real-Time Logging**: SSE for instant updates
- **Database Indexing**: Fast property lookups
- **Cached LLM Responses**: Saves request/response for debugging

---

*This workflow ensures reliable, sequential, and user-isolated property report generation with comprehensive logging and error handling.*

