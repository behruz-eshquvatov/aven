import { apiRequest } from "../lib/apiClient";

export async function uploadSuperAdminBinary(path, file, fieldName, fallbackName) {
  const formData = new FormData();
  formData.append(fieldName, file, file?.name || fallbackName);
  return apiRequest(path, {
    method: "POST",
    auth: true,
    body: formData,
  });
}

export async function uploadListeningAudio(path, file) {
  return uploadSuperAdminBinary(path, file, "audio", `audio-${Date.now()}.mp3`);
}

export async function extractSuperAdminFromImage(path, file) {
  return uploadSuperAdminBinary(path, file, "image", `image-${Date.now()}.png`);
}

export async function uploadWritingTask1Visual(path, file) {
  return uploadSuperAdminBinary(path, file, "image", `writing-task1-${Date.now()}.png`);
}
