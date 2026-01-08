#!/bin/bash
# Initialize LocalStack S3 bucket for zen-agent sessions

echo "Creating S3 bucket for zen-agent sessions..."

awslocal s3 mb s3://zen-agent-sessions

echo "S3 bucket created successfully!"
awslocal s3 ls
