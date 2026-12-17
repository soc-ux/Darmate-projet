

locals {
  # Nom deterministe pour retrouver le meme bucket S3 apres chaque destroy/apply
  bucket_name = "${var.project_name}-photos-annonces-pbjtgsse"
}

resource "terraform_data" "s3_bucket" {
  input = local.bucket_name

  provisioner "local-exec" {
    interpreter = ["PowerShell", "-Command"]
    command     = <<-EOT
      aws s3api head-bucket --bucket ${local.bucket_name} --region ${var.aws_region} 2>$null
      if ($LASTEXITCODE -ne 0) {
        aws s3api create-bucket --bucket ${local.bucket_name} --region ${var.aws_region}
        aws s3api put-public-access-block --bucket ${local.bucket_name} --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
        aws s3api put-bucket-versioning --bucket ${local.bucket_name} --versioning-configuration Status=Enabled
      }
      if (Test-Path "F:\darmate-backup-s3") {
        aws s3 sync "F:\darmate-backup-s3" "s3://${local.bucket_name}" --region ${var.aws_region}
      }
    EOT
  }

  provisioner "local-exec" {
    when        = destroy
    interpreter = ["PowerShell", "-Command"]
    command     = <<-EOT
      New-Item -ItemType Directory -Force -Path "F:\darmate-backup-s3" | Out-Null
      aws s3 sync "s3://${self.output}" "F:\darmate-backup-s3"
      $versions = aws s3api list-object-versions --bucket "${self.output}" --output json | ConvertFrom-Json
      if ($versions.Versions) {
        $versions.Versions | ForEach-Object { aws s3api delete-object --bucket "${self.output}" --key $_.Key --version-id $_.VersionId | Out-Null }
      }
      if ($versions.DeleteMarkers) {
        $versions.DeleteMarkers | ForEach-Object { aws s3api delete-object --bucket "${self.output}" --key $_.Key --version-id $_.VersionId | Out-Null }
      }
      aws s3 rb "s3://${self.output}" --force
    EOT
  }
}
