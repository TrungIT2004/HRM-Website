package com.minhtrung.hrm.ai.services;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

/** PBAC: chat phải gửi tên phòng ban chuẩn enum để khớp allowed_departments trong AI DB. */
class AiServiceClientDeptTest {

    @Test
    void normalizeDeptMapsShortNameToCanonical() {
        assertEquals("Information Technology", AiServiceClient.normalizeDept("IT"));
        assertEquals("Sales", AiServiceClient.normalizeDept(" sales "));
        assertEquals("ALL", AiServiceClient.normalizeDept(null));
        assertEquals("ALL", AiServiceClient.normalizeDept("  "));
        assertEquals("Unknown Dept", AiServiceClient.normalizeDept("Unknown Dept"));
    }
}
