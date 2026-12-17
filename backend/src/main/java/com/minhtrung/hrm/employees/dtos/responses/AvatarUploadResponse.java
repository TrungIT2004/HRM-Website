package com.minhtrung.hrm.employees.dtos.responses;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class AvatarUploadResponse {
    private String profilePicUrl;
    private String message;
    
    // S3 storage fields
    private String s3ObjectKey;
    private String s3Bucket;
}
