; ModuleID = 'LLVMDialectModule'
source_filename = "LLVMDialectModule"
target datalayout = "e-p:64:64-p1:64:64-p2:32:32-p3:32:32-p4:64:64-p5:32:32-p6:32:32-p7:160:256:256:32-p8:128:128:128:48-p9:192:256:256:32-i64:64-v16:16-v24:32-v32:32-v48:64-v96:128-v192:256-v256:256-v512:512-v1024:1024-v2048:2048-n32:64-S32-A5-G1-ni:7:8:9"

define amdgpu_kernel void @gemm_v0_0(ptr addrspace(1) %0, <{ <{ i32, i32 }>, <{ i64 }> }> %1, ptr addrspace(1) %2, <{ <{ i32, i32 }>, <{ i64 }> }> %3, ptr addrspace(1) %4, <{ <{ i32, i32 }>, <{ i64 }> }> %5) #0 !reqd_work_group_size !1 {
  %7 = call range(i32 0, 64) i32 @llvm.amdgcn.workitem.id.x()
  %8 = sext i32 %7 to i64
  %9 = trunc i64 %8 to i32
  %10 = srem i32 %9, 16
  %11 = ashr i32 %9, 4
  %12 = mul i32 %11, 8
  %13 = mul i32 %10, 32
  %14 = add nsw i32 %12, %13
  %15 = getelementptr bfloat, ptr addrspace(1) %0, i32 %14
  %16 = load <8 x bfloat>, ptr addrspace(1) %15, align 2
  %17 = bitcast <8 x bfloat> %16 to <8 x i16>
  %18 = add nsw i32 %14, 512
  %19 = getelementptr bfloat, ptr addrspace(1) %0, i32 %18
  %20 = load <8 x bfloat>, ptr addrspace(1) %19, align 2
  %21 = bitcast <8 x bfloat> %20 to <8 x i16>
  %22 = getelementptr bfloat, ptr addrspace(1) %2, i32 %14
  %23 = load <8 x bfloat>, ptr addrspace(1) %22, align 2
  %24 = bitcast <8 x bfloat> %23 to <8 x i16>
  %25 = getelementptr bfloat, ptr addrspace(1) %2, i32 %18
  %26 = load <8 x bfloat>, ptr addrspace(1) %25, align 2
  %27 = bitcast <8 x bfloat> %26 to <8 x i16>
  %28 = shufflevector <8 x i16> %17, <8 x i16> poison, <4 x i32> <i32 0, i32 1, i32 2, i32 3>
  %29 = shufflevector <8 x i16> %24, <8 x i16> poison, <4 x i32> <i32 0, i32 1, i32 2, i32 3>
  %30 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %28, <4 x i16> %29, <4 x float> zeroinitializer, i32 0, i32 0, i32 0)
  %31 = shufflevector <8 x i16> %17, <8 x i16> poison, <4 x i32> <i32 4, i32 5, i32 6, i32 7>
  %32 = shufflevector <8 x i16> %24, <8 x i16> poison, <4 x i32> <i32 4, i32 5, i32 6, i32 7>
  %33 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %31, <4 x i16> %32, <4 x float> %30, i32 0, i32 0, i32 0)
  %34 = shufflevector <8 x i16> %27, <8 x i16> poison, <4 x i32> <i32 0, i32 1, i32 2, i32 3>
  %35 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %28, <4 x i16> %34, <4 x float> zeroinitializer, i32 0, i32 0, i32 0)
  %36 = shufflevector <8 x i16> %27, <8 x i16> poison, <4 x i32> <i32 4, i32 5, i32 6, i32 7>
  %37 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %31, <4 x i16> %36, <4 x float> %35, i32 0, i32 0, i32 0)
  %38 = shufflevector <8 x i16> %21, <8 x i16> poison, <4 x i32> <i32 0, i32 1, i32 2, i32 3>
  %39 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %38, <4 x i16> %29, <4 x float> zeroinitializer, i32 0, i32 0, i32 0)
  %40 = shufflevector <8 x i16> %21, <8 x i16> poison, <4 x i32> <i32 4, i32 5, i32 6, i32 7>
  %41 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %40, <4 x i16> %32, <4 x float> %39, i32 0, i32 0, i32 0)
  %42 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %38, <4 x i16> %34, <4 x float> zeroinitializer, i32 0, i32 0, i32 0)
  %43 = call <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16> %40, <4 x i16> %36, <4 x float> %42, i32 0, i32 0, i32 0)
  %44 = extractelement <4 x float> %33, i64 0
  %45 = mul i32 %11, 4
  %46 = mul i32 %11, 128
  %47 = add nsw i32 %10, %46
  %48 = getelementptr float, ptr addrspace(1) %4, i32 %47
  store float %44, ptr addrspace(1) %48, align 4
  %49 = extractelement <4 x float> %33, i64 1
  %50 = add i32 %45, 1
  %51 = mul i32 %50, 32
  %52 = add nsw i32 %10, %51
  %53 = getelementptr float, ptr addrspace(1) %4, i32 %52
  store float %49, ptr addrspace(1) %53, align 4
  %54 = extractelement <4 x float> %33, i64 2
  %55 = add i32 %45, 2
  %56 = mul i32 %55, 32
  %57 = add nsw i32 %10, %56
  %58 = getelementptr float, ptr addrspace(1) %4, i32 %57
  store float %54, ptr addrspace(1) %58, align 4
  %59 = extractelement <4 x float> %33, i64 3
  %60 = add i32 %45, 3
  %61 = mul i32 %60, 32
  %62 = add nsw i32 %10, %61
  %63 = getelementptr float, ptr addrspace(1) %4, i32 %62
  store float %59, ptr addrspace(1) %63, align 4
  %64 = extractelement <4 x float> %37, i64 0
  %65 = add nsw i32 %10, 16
  %66 = add nsw i32 %65, %46
  %67 = getelementptr float, ptr addrspace(1) %4, i32 %66
  store float %64, ptr addrspace(1) %67, align 4
  %68 = extractelement <4 x float> %37, i64 1
  %69 = add nsw i32 %65, %51
  %70 = getelementptr float, ptr addrspace(1) %4, i32 %69
  store float %68, ptr addrspace(1) %70, align 4
  %71 = extractelement <4 x float> %37, i64 2
  %72 = add nsw i32 %65, %56
  %73 = getelementptr float, ptr addrspace(1) %4, i32 %72
  store float %71, ptr addrspace(1) %73, align 4
  %74 = extractelement <4 x float> %37, i64 3
  %75 = add nsw i32 %65, %61
  %76 = getelementptr float, ptr addrspace(1) %4, i32 %75
  store float %74, ptr addrspace(1) %76, align 4
  %77 = extractelement <4 x float> %41, i64 0
  %78 = add nsw i32 %47, 512
  %79 = getelementptr float, ptr addrspace(1) %4, i32 %78
  store float %77, ptr addrspace(1) %79, align 4
  %80 = extractelement <4 x float> %41, i64 1
  %81 = add nsw i32 %52, 512
  %82 = getelementptr float, ptr addrspace(1) %4, i32 %81
  store float %80, ptr addrspace(1) %82, align 4
  %83 = extractelement <4 x float> %41, i64 2
  %84 = add nsw i32 %57, 512
  %85 = getelementptr float, ptr addrspace(1) %4, i32 %84
  store float %83, ptr addrspace(1) %85, align 4
  %86 = extractelement <4 x float> %41, i64 3
  %87 = add nsw i32 %62, 512
  %88 = getelementptr float, ptr addrspace(1) %4, i32 %87
  store float %86, ptr addrspace(1) %88, align 4
  %89 = extractelement <4 x float> %43, i64 0
  %90 = add nsw i32 %66, 512
  %91 = getelementptr float, ptr addrspace(1) %4, i32 %90
  store float %89, ptr addrspace(1) %91, align 4
  %92 = extractelement <4 x float> %43, i64 1
  %93 = add nsw i32 %69, 512
  %94 = getelementptr float, ptr addrspace(1) %4, i32 %93
  store float %92, ptr addrspace(1) %94, align 4
  %95 = extractelement <4 x float> %43, i64 2
  %96 = add nsw i32 %72, 512
  %97 = getelementptr float, ptr addrspace(1) %4, i32 %96
  store float %95, ptr addrspace(1) %97, align 4
  %98 = extractelement <4 x float> %43, i64 3
  %99 = add nsw i32 %75, 512
  %100 = getelementptr float, ptr addrspace(1) %4, i32 %99
  store float %98, ptr addrspace(1) %100, align 4
  ret void
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare noundef range(i32 0, 1024) i32 @llvm.amdgcn.workitem.id.x() #1

; Function Attrs: convergent nocallback nocreateundeforpoison nofree nosync nounwind willreturn memory(none)
declare <4 x float> @llvm.amdgcn.mfma.f32.16x16x16bf16.1k(<4 x i16>, <4 x i16>, <4 x float>, i32 immarg, i32 immarg, i32 immarg) #2

attributes #0 = { "amdgpu-flat-work-group-size"="64,64" "amdgpu-waves-per-eu"="1" "uniform-work-group-size" }
attributes #1 = { nocallback nofree nosync nounwind speculatable willreturn memory(none) }
attributes #2 = { convergent nocallback nocreateundeforpoison nofree nosync nounwind willreturn memory(none) }

!llvm.module.flags = !{!0}

!0 = !{i32 2, !"Debug Info Version", i32 3}
!1 = !{i32 64, i32 1, i32 1}
