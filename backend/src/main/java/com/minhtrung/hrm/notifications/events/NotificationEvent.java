package com.minhtrung.hrm.notifications.events;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import com.minhtrung.hrm.notifications.entities.NotificationPriority;
import com.minhtrung.hrm.notifications.entities.NotificationType;

import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

@AllArgsConstructor
@NoArgsConstructor
@Getter
@Setter
public class NotificationEvent {
    private UUID recipientUserId;
    private NotificationType type;
    private String title;
    private String body;
    private UUID referenceId;
    private String referenceType;
    private NotificationPriority priority = NotificationPriority.NORMAL;
    private Map<String, Object> metadata;

    /** Null-tolerant metadata map: Map.of() ném NPE khi field tùy chọn null (vd. rejectionReason lúc duyệt). */
    public static Map<String, Object> metadataOf(Object... keyValues) {
        Map<String, Object> metadata = new HashMap<>();
        for (int i = 0; i < keyValues.length; i += 2) {
            metadata.put((String) keyValues[i], keyValues[i + 1]);
        }
        return metadata;
    }
}