output "bucket_name" {
  value = null_resource.create_bucket.triggers.bucket_name
}