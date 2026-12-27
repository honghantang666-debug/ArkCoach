#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE a,HINSTANCE b,LPWSTR c,int d){
 WCHAR path[32768], exe[32768], args[]=L"pythonw.exe -B -X utf8 src\\main.py";
 DWORD n=GetModuleFileNameW(NULL,path,32768);
 if(!n || n>32700) return 1;
 *wcsrchr(path,L'\\')=0;
 wcscpy(exe,path);wcscat(exe,L"\\bin\\pythonw.exe");
 STARTUPINFOW s={0}; s.cb=sizeof(s); PROCESS_INFORMATION pi={0};
 if(!SetCurrentDirectoryW(path)||GetFileAttributesW(L"src\\main.py")==INVALID_FILE_ATTRIBUTES||!CreateProcessW(exe,args,NULL,NULL,FALSE,0,NULL,path,&s,&pi)){
 MessageBoxW(NULL,L"Please extract the complete ZIP before opening ArkCoach. Keep bin and src next to ArkCoach.exe.",L"ArkCoach",MB_ICONERROR);return 1;}
 CloseHandle(pi.hThread);CloseHandle(pi.hProcess);return 0;
}
