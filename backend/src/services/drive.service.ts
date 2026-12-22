import { PrismaClient, DriveStatus, Prisma } from '@prisma/client';
import { logAudit } from './audit.service';
import { NotificationService } from './notification.service';

const prisma = new PrismaClient();

export class DriveServiceError extends Error {
  constructor(public statusCode: number, public code: string, message: string) {
    super(message);
    this.name = 'DriveServiceError';
  }
}

export async function createDrive(userId: string, data: any) {
  const recruiter = await prisma.recruiter.findUnique({
    where: { userId },
    include: { memberships: { where: { status: 'APPROVED' } } }
  });

  if (!recruiter) {
    throw new DriveServiceError(404, 'NOT_FOUND', 'Recruiter profile not found');
  }

  if (recruiter.verificationStatus !== 'APPROVED') {
    throw new DriveServiceError(403, 'UNAUTHORIZED', 'Only approved recruiters can create drives');
  }

  const allowedCompanyIds = new Set<string>();
  if (recruiter.companyId) {
    allowedCompanyIds.add(recruiter.companyId);
  }
  for (const m of recruiter.memberships || []) {
    allowedCompanyIds.add(m.companyId);
  }

  if (allowedCompanyIds.size === 0) {
    throw new DriveServiceError(403, 'UNAUTHORIZED', 'Recruiter does not belong to any approved company');
  }

  const companyId = data.companyId || recruiter.companyId || (recruiter.memberships && recruiter.memberships[0]?.companyId);
  if (!companyId || !allowedCompanyIds.has(companyId)) {
    throw new DriveServiceError(403, 'FORBIDDEN', 'You do not have access to create drives for this company');
  }

    const start = new Date(data.applicationStartAt);
    const end = new Date(data.applicationEndAt);
    if (isNaN(start.getTime()) || isNaN(end.getTime()) || start >= end) {
      throw new DriveServiceError(400, 'BAD_REQUEST', 'Invalid application dates');
    }
    
    if (data.salaryMin !== undefined && data.salaryMax !== undefined && data.salaryMin !== null && data.salaryMax !== null) {
      if (Number(data.salaryMin) > Number(data.salaryMax)) {
        throw new DriveServiceError(400, 'BAD_REQUEST', 'Minimum salary cannot be greater than maximum salary');
      }
    }

    const driveData = {
      title: data.title,
      jobTitle: data.jobTitle,
      description: data.description,
      employmentType: data.employmentType,
      jobType: data.jobType,
      location: data.location,
      workMode: data.workMode,
      salaryMin: data.salaryMin ?? null,
      salaryMax: data.salaryMax ?? null,
      salaryCurrency: data.salaryCurrency || 'INR',
      salaryPeriod: data.salaryPeriod || 'YEARLY',
      openingCount: data.openingCount ?? null,
      graduationYear: data.graduationYear ?? null,
      applicationStartAt: start,
      applicationEndAt: end,
      driveDate: data.driveDate ? new Date(data.driveDate) : null,
      selectionProcess: data.selectionProcess || null,
      companyId: companyId,
      createdByRecruiterId: recruiter.id,
      status: DriveStatus.DRAFT,
    };

  const drive = await prisma.placementDrive.create({
    data: driveData,
  });

  await logAudit({
    actorUserId: userId,
    action: 'DRIVE_CREATED',
    entityType: 'PlacementDrive',
    entityId: drive.id,
    metadata: { title: drive.title }
  });

  return drive;
}

export async function updateDrive(userId: string, driveId: string, data: any) {
  const recruiter = await prisma.recruiter.findUnique({
    where: { userId },
    include: { memberships: { where: { status: 'APPROVED' } } }
  });

  if (!recruiter) {
    throw new DriveServiceError(403, 'UNAUTHORIZED', 'Unauthorized');
  }

  const drive = await prisma.placementDrive.findUnique({ where: { id: driveId } });
  if (!drive) {
    throw new DriveServiceError(404, 'NOT_FOUND', 'Drive not found');
  }

  const allowedCompanyIds = new Set<string>();
  if (recruiter.companyId) allowedCompanyIds.add(recruiter.companyId);
  for (const m of recruiter.memberships || []) allowedCompanyIds.add(m.companyId);

  if (!allowedCompanyIds.has(drive.companyId)) {
    throw new DriveServiceError(403, 'FORBIDDEN', 'Not authorized to edit this drive');
  }

  if (drive.status !== 'DRAFT') {
    throw new DriveServiceError(400, 'INVALID_STATE', 'Only draft drives can be edited');
  }

  const updatedData: any = { ...data };
  if (data.applicationStartAt) updatedData.applicationStartAt = new Date(data.applicationStartAt);
  if (data.applicationEndAt) updatedData.applicationEndAt = new Date(data.applicationEndAt);
  if (data.driveDate) updatedData.driveDate = new Date(data.driveDate);

  const start = updatedData.applicationStartAt || drive.applicationStartAt;
  const end = updatedData.applicationEndAt || drive.applicationEndAt;

  if (isNaN(start.getTime()) || isNaN(end.getTime()) || start >= end) {
    throw new DriveServiceError(400, 'BAD_REQUEST', 'Invalid application dates');
  }

  const sMin = updatedData.salaryMin !== undefined ? updatedData.salaryMin : drive.salaryMin;
  const sMax = updatedData.salaryMax !== undefined ? updatedData.salaryMax : drive.salaryMax;

  if (sMin !== null && sMax !== null && Number(sMin) > Number(sMax)) {
    throw new DriveServiceError(400, 'BAD_REQUEST', 'Minimum salary cannot be greater than maximum salary');
  }

  const updated = await prisma.placementDrive.update({
    where: { id: driveId },
    data: updatedData,
  });

  await logAudit({
    actorUserId: userId,
    action: 'DRIVE_UPDATED',
    entityType: 'PlacementDrive',
    entityId: driveId,
    metadata: { title: updated.title }
  });

  return updated;
}

export async function updateDriveRequirements(userId: string, driveId: string, data: any) {
  const recruiter = await prisma.recruiter.findUnique({
    where: { userId },
    include: { memberships: { where: { status: 'APPROVED' } } }
  });

  if (!recruiter) {
    throw new DriveServiceError(403, 'UNAUTHORIZED', 'Unauthorized');
  }

  const drive = await prisma.placementDrive.findUnique({ where: { id: driveId } });
  if (!drive) {
    throw new DriveServiceError(404, 'NOT_FOUND', 'Drive not found');
  }

  const allowedCompanyIds = new Set<string>();
  if (recruiter.companyId) allowedCompanyIds.add(recruiter.companyId);
  for (const m of recruiter.memberships || []) allowedCompanyIds.add(m.companyId);

  if (!allowedCompanyIds.has(drive.companyId)) {
    throw new DriveServiceError(403, 'FORBIDDEN', 'Not authorized to edit this drive');
  }

  if (drive.status !== 'DRAFT') {
    throw new DriveServiceError(400, 'INVALID_STATE', 'Only draft drives can have requirements edited');
  }

  const { requiredSkills, preferredSkills, ...rest } = data;

  const reqData: Prisma.DriveRequirementCreateInput = {
    ...rest,
    placementDrive: { connect: { id: driveId } },
  };

  if (requiredSkills && requiredSkills.length > 0) {
    reqData.requiredSkills = { connect: requiredSkills.map((id: string) => ({ id })) };
  }
  if (preferredSkills && preferredSkills.length > 0) {
    reqData.preferredSkills = { connect: preferredSkills.map((id: string) => ({ id })) };
  }

  const updateData: Prisma.DriveRequirementUpdateInput = {
    ...rest,
  };
  if (requiredSkills !== undefined) {
    updateData.requiredSkills = { set: requiredSkills.map((id: string) => ({ id })) };
  }
  if (preferredSkills !== undefined) {
    updateData.preferredSkills = { set: preferredSkills.map((id: string) => ({ id })) };
  }

  const updated = await prisma.driveRequirement.upsert({
    where: { placementDriveId: driveId },
    update: updateData,
    create: reqData,
  });

  await logAudit({
    actorUserId: userId,
    action: 'DRIVE_REQUIREMENTS_UPDATED',
    entityType: 'PlacementDrive',
    entityId: driveId,
    metadata: {}
  });

  return updated;
}

export async function updateDriveStatus(userId: string, driveId: string, status: DriveStatus, reason?: string, isOfficer = false) {
  const drive = await prisma.placementDrive.findUnique({ where: { id: driveId } });
  if (!drive) throw new DriveServiceError(404, 'NOT_FOUND', 'Drive not found');

  if (!isOfficer) {
    const recruiter = await prisma.recruiter.findUnique({ where: { userId }, include: { memberships: true }});
    if (!recruiter || (drive.companyId !== recruiter.companyId && !recruiter.memberships.some(m => m.companyId === drive.companyId))) {
      throw new DriveServiceError(403, 'FORBIDDEN', 'Not authorized');
    }
  }

  // Status Machine Logic
  if (status === 'PENDING_APPROVAL') {
    if (drive.status !== 'DRAFT') throw new DriveServiceError(400, 'INVALID_TRANSITION', 'Only DRAFT drives can be submitted');
    if (isOfficer) throw new DriveServiceError(403, 'FORBIDDEN', 'Officers cannot submit drafts');
  }
  
  if (status === 'PUBLISHED') {
    if (!isOfficer) throw new DriveServiceError(403, 'FORBIDDEN', 'Only officers can publish drives');
    if (drive.status !== 'PENDING_APPROVAL') throw new DriveServiceError(400, 'INVALID_TRANSITION', 'Only pending drives can be published');
  }

  if (status === 'DRAFT') { // Rejection
    if (!isOfficer) throw new DriveServiceError(403, 'FORBIDDEN', 'Only officers can reject drives');
    if (drive.status !== 'PENDING_APPROVAL') throw new DriveServiceError(400, 'INVALID_TRANSITION', 'Only pending drives can be rejected');
  }

  const updated = await prisma.placementDrive.update({
    where: { id: driveId },
    data: { status },
    include: { createdByRecruiter: { select: { userId: true } }, company: { select: { name: true } } }
  });

  await logAudit({
    actorUserId: userId,
    action: `DRIVE_STATUS_CHANGED_TO_${status}`,
    entityType: 'PlacementDrive',
    entityId: driveId,
    metadata: { previousStatus: drive.status, reason }
  });

  // Notify recruiter
  if (status === 'PUBLISHED') {
    await NotificationService.sendNotification({
      userId: updated.createdByRecruiter.userId,
      type: 'NEW_DRIVE',
      title: 'Drive Published',
      message: `Your placement drive "${updated.title}" has been approved and published.`,
      metadata: { driveId }
    });

    // Notify all approved students about the new drive
    const students = await prisma.student.findMany({
      where: { user: { status: 'ACTIVE' }, profileCompletionPct: 100 },
      select: { userId: true }
    });
    
    if (students.length > 0) {
      await prisma.notification.createMany({
        data: students.map(s => ({
          userId: s.userId,
          type: 'NEW_DRIVE',
          title: 'New Placement Drive',
          message: `A new placement drive "${updated.title}" from ${updated.company?.name || 'a company'} has been published!`,
          metadata: { driveId },
          channel: 'IN_APP',
        }))
      });
    }
  } else if (status === 'DRAFT') {
    await NotificationService.sendNotification({
      userId: updated.createdByRecruiter.userId,
      type: 'SYSTEM',
      title: 'Drive Rejected',
      message: `Your placement drive "${updated.title}" was rejected and returned to draft status.${reason ? ' Reason: ' + reason : ''}`,
      metadata: { driveId }
    });
  }

  return updated;
}

export async function getDriveById(driveId: string) {
  const drive = await prisma.placementDrive.findUnique({
    where: { id: driveId },
    include: {
      company: true,
      requirements: {
        include: { requiredSkills: true, preferredSkills: true }
      }
    }
  });
  if (!drive) throw new DriveServiceError(404, 'NOT_FOUND', 'Drive not found');

  const auditLogs = await prisma.auditLog.findMany({
    where: { entityType: 'PlacementDrive', entityId: driveId },
    orderBy: { createdAt: 'desc' }
  });

  return { ...drive, auditLogs };
}

export async function listRecruiterDrives(userId: string) {
  const recruiter = await prisma.recruiter.findUnique({
    where: { userId },
    include: { memberships: true }
  });
  if (!recruiter) return [];

  const companyIds = recruiter.memberships.map(m => m.companyId);
  if (recruiter.companyId) {
    companyIds.push(recruiter.companyId);
  }

  return prisma.placementDrive.findMany({
    where: { companyId: { in: companyIds } },
    include: { company: true, _count: { select: { applications: true } } },
    orderBy: { createdAt: 'desc' }
  });
}

export async function getRecruiterDriveById(userId: string, driveId: string) {
  const recruiter = await prisma.recruiter.findUnique({
    where: { userId },
    include: { memberships: true }
  });
  if (!recruiter) throw new DriveServiceError(403, 'UNAUTHORIZED', 'Unauthorized');

  const drive = await prisma.placementDrive.findUnique({
    where: { id: driveId },
    include: {
      company: true,
      requirements: {
        include: { requiredSkills: true, preferredSkills: true }
      }
    }
  });
  
  if (!drive) throw new DriveServiceError(404, 'NOT_FOUND', 'Drive not found');

  const companyIds = recruiter.memberships.map(m => m.companyId);
  if (recruiter.companyId) {
    companyIds.push(recruiter.companyId);
  }

  if (!companyIds.includes(drive.companyId)) {
    throw new DriveServiceError(403, 'FORBIDDEN', 'Not authorized to view this drive');
  }

  const auditLogs = await prisma.auditLog.findMany({
    where: { entityType: 'PlacementDrive', entityId: driveId },
    orderBy: { createdAt: 'desc' }
  });

  return { ...drive, auditLogs };
}

export async function listOfficerDrives() {
  return prisma.placementDrive.findMany({
    include: { company: true },
    orderBy: { createdAt: 'desc' }
  });
}

export async function listStudentDrives() {
  return prisma.placementDrive.findMany({
    where: { status: 'PUBLISHED' },
    include: { company: true },
    orderBy: { applicationStartAt: 'desc' }
  });
}
