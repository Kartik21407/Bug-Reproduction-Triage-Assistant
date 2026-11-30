// Queries and mutations for the screenshots and PDFs on one report.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { AttachmentRead } from '@/types/api';

export const attachmentKeys = {
  list: (reportId: string) => ['reports', 'attachments', reportId] as const,
};

export function uploadAttachment(reportId: string, file: File) {
  return api.upload<AttachmentRead>(`/reports/${reportId}/attachments`, file);
}

export function useAttachments(reportId: string) {
  return useQuery({
    queryKey: attachmentKeys.list(reportId),
    queryFn: () => api.get<AttachmentRead[]>(`/reports/${reportId}/attachments`),
  });
}

export function useUploadAttachment(reportId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadAttachment(reportId, file),
    onSettled: () => queryClient.invalidateQueries({ queryKey: attachmentKeys.list(reportId) }),
  });
}

export function useDeleteAttachment(reportId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (attachmentId: string) =>
      api.delete<void>(`/reports/${reportId}/attachments/${attachmentId}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: attachmentKeys.list(reportId) }),
  });
}
