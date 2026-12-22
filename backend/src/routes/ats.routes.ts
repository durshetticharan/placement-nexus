import { Router } from 'express';
import { requireAuth, requireRole } from '../middleware/auth.middleware';
import { analyzeResume, matchResume } from '../controllers/ats.controller';
import multer from 'multer';

const router = Router();
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 10 * 1024 * 1024 }, // 10 MB
  fileFilter: (_req, file, cb) => {
    const name = file.originalname.toLowerCase();
    if (
      file.mimetype === 'application/pdf' ||
      file.mimetype === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' ||
      file.mimetype === 'application/msword' ||
      name.endsWith('.pdf') ||
      name.endsWith('.docx') ||
      name.endsWith('.doc')
    ) {
      cb(null, true);
    } else {
      cb(new Error('Only PDF and DOCX files are allowed for resume upload.'));
    }
  }
});

router.post(
  '/analyze',
  requireAuth,
  requireRole(['STUDENT']),
  upload.single('resume'),
  analyzeResume
);

router.post(
  '/match',
  requireAuth,
  requireRole(['STUDENT']),
  upload.single('resume'),
  matchResume
);

export default router;
