# Testing Guide

## Backend Tests & Linting
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check app tests --ignore E501
```

## Frontend Tests & Production Build
```powershell
cd frontend
npm test
npm run build
```
