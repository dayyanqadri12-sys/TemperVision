# TamperVision project flow

## Authentication

1. `LoginForm.jsx` calls `frontend/src/services/authApi.js`.
2. `authApi.js` sends JSON to `backend/app/routes/auth.py`.
3. `auth.py` checks the `users` table through SQLAlchemy.
4. A signed JWT is returned and stored by `frontend/src/utils/authSession.js`.
5. Protected analysis requests send `Authorization: Bearer <token>`.

## Image analysis

1. `UploadPage.jsx` validates the browser file and calls `createAnalysis`.
2. `analysisApi.js` sends multipart form data to `POST /analyses`.
3. `backend/app/routes/analyses.py` verifies ownership, size and real image
   format, stores the file and inserts a queued `Analysis` row.
4. FastAPI runs `backend/app/analysis_service.py` as a background task.
5. `TamperVisionEnsemble` loads the validation-selected classifier checkpoint.
6. `TamperLocalizer` loads the validation-selected heatmap checkpoint.
7. The database row is updated to `completed` with probabilities and paths.
8. `ProcessingPage.jsx` polls the detail endpoint until completion.
9. Result pages fetch protected evidence with the same JWT.

## API routes

| Method | Route | Purpose |
|---|---|---|
| POST | `/auth/register` | Create a user |
| POST | `/auth/login` | Verify credentials and return JWT |
| GET | `/auth/me` | Restore the current session |
| POST | `/analyses` | Upload and queue an image |
| GET | `/analyses` | List the current user's analyses |
| GET | `/analyses/dashboard` | Return real dashboard summary |
| GET | `/analyses/{id}` | Poll or inspect one result |
| GET | `/analyses/{id}/assets/{name}` | Download protected evidence |
| DELETE | `/analyses/{id}` | Delete one owned analysis |

## Generated evidence

Each completed analysis stores the original under `uploads/analyses/<user>/`
and generated files under `outputs/analyses/<analysis-id>/`:

- `mask.png`: thresholded binary suspicious pixels
- `heatmap.png`: colored suspicious regions on a black background
- `overlay.png`: heatmap blended onto the original image
- `tampervision_report.pdf`: one-page result and limitation notice

## Security boundaries

- Passwords are Argon2-hashed; plaintext passwords are never stored.
- Asset routes verify that the requested analysis belongs to the JWT user.
- Uploaded paths are generated UUIDs, not user-controlled paths.
- Files must decode as JPG, PNG or WEBP and remain below 10 MB.
- Asset paths must resolve inside configured upload/output roots.
- Database rows from another user return `404`, avoiding information leakage.
