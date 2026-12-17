package com.minhtrung.hrm.employees.services;

import com.minhtrung.hrm.services.PhotoStorageService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.time.LocalDate;
import java.time.LocalTime;

/**
 * Service for storing employee avatars in the "avatar" bucket.
 * Flat structure: EMP001_Hoang-Le-Minh-Trung.jpg
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class AvatarStorageService {

    private final PhotoStorageService photoStorageService;

    /**
     * Store an employee avatar to the avatars bucket.
     * 
     * @param file           The avatar image file
     * @param employeeCode   Employee code (e.g., EMP001)
     * @param fullName       Employee full name (e.g., Hoang Le Minh Trung)
     * @return S3 object key or local path, or null if both fail
     */
    public String storeAvatar(MultipartFile file, String employeeCode, String fullName) {
        // For avatars, we use a simple base name (will become employeeCode_fullName.ext)
        String baseName = employeeCode + "_" + fullName;
        
        // Use "avatars" bucket type - flat structure, no date folders
        return photoStorageService.store(
            file, 
            "avatars",         // bucket type
            "avatar",          // prefix (not really used for avatars)
            baseName, 
            LocalDate.now(), 
            LocalTime.now(), 
            employeeCode, 
            fullName
        );
    }

    /**
     * Resolve a stored avatar reference to a presigned URL or local path.
     */
    public String resolveAvatar(String reference) {
        return photoStorageService.resolve("avatars", reference);
    }

    /**
     * Generate a presigned URL with custom TTL (for Google Doc Viewer - longer TTL)
     */
    public String resolveAvatarWithTTL(String reference, java.time.Duration ttl) {
        return photoStorageService.resolveWithTTL("avatars", reference, ttl);
    }
}