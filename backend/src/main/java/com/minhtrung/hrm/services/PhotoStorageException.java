package com.minhtrung.hrm.services;

public class PhotoStorageException extends RuntimeException {
    private static final long serialVersionUID = 1L;

    public PhotoStorageException(String msg) {
        super(msg);
    }

    public PhotoStorageException(String msg, Throwable cause) {
        super(msg, cause);
    }
}