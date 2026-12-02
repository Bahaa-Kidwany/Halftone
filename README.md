# Halftone CAD Application

This repository contains the Halftone CAD application, featuring a custom pipeline, standard/symmetry panel sizing modes, and a 3D preview mode.

## Getting Started

All development commands and application source files are located inside the folder `13 16-2-2026`. Navigate to this directory before running any commands:

```powershell
cd "13 16-2-2026"
```

### 1. Environment Setup

Activate the pre-configured Python virtual environment:
- **PowerShell**:
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
- **Command Prompt**:
  ```cmd
  .\.venv\Scripts\activate.bat
  ```

### 2. Running the Application

To start the graphical interface, run:
```powershell
python main.py
```

### 3. Running Unit Tests

Run the full test suite with a local temporary directory to avoid permissions issues:
```powershell
pytest --basetemp=temp_pytest
```

### 4. Building the Packaged App

To build the standalone packaged executable (defaulting to the high-performance CPU fallback 3D view):
```powershell
powershell .\scripts\build_app_clean.ps1 -SkipNativeBuild
```

The compiled application will be built and placed in the folder:
`13 16-2-2026/dist_clean/main/main.exe`